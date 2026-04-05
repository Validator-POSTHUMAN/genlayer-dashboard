import { createClient } from 'genlayer-js';
import { testnetAsimov, testnetBradbury } from 'genlayer-js/chains';

const NETWORKS = {
  asimov: {
    slug: 'asimov',
    label: 'Testnet Asimov',
    chain: testnetAsimov,
  },
  bradbury: {
    slug: 'bradbury',
    label: 'Testnet Bradbury',
    chain: testnetBradbury,
  },
};

function normalizeNetwork(value) {
  const key = String(value || 'asimov').trim().toLowerCase();
  return NETWORKS[key] || NETWORKS.asimov;
}

function isAddress(value) {
  return /^0x[a-fA-F0-9]{40}$/.test(String(value || ''));
}

function toSerializable(value) {
  if (typeof value === 'bigint') return value.toString();
  if (value instanceof Date) return value.toISOString();
  if (Array.isArray(value)) return value.map((item) => toSerializable(item));
  if (value && typeof value === 'object') {
    const out = {};
    for (const [key, item] of Object.entries(value)) {
      out[key] = toSerializable(item);
    }
    return out;
  }
  return value;
}

function pickAddress(item) {
  if (!item) return '';
  if (typeof item === 'string') return isAddress(item) ? item : '';
  const candidates = [
    item.address,
    item.validator,
    item.validatorAddress,
    item.validator_address,
    item.owner,
  ];
  const found = candidates.find((value) => isAddress(value));
  return found || '';
}

function sumCounts(...values) {
  return values.filter((v) => Number.isFinite(v)).reduce((acc, v) => acc + Number(v), 0);
}

function parseAmount(value) {
  if (value === null || value === undefined) return null;
  if (typeof value === 'number') return Number.isFinite(value) ? value : null;
  if (typeof value === 'bigint') return Number(value);
  const s = String(value).trim();
  if (!s) return null;
  const match = s.match(/-?[\d,.]+/);
  if (!match) return null;
  const normalized = match[0].replace(/,/g, '');
  const n = Number(normalized);
  return Number.isFinite(n) ? n : null;
}

function parseBigNumberish(value) {
  if (value === null || value === undefined) return null;
  if (typeof value === 'bigint') return value;
  if (typeof value === 'number' && Number.isFinite(value)) return BigInt(Math.trunc(value));
  const s = String(value).trim();
  if (!s) return null;
  if (/^-?\d+$/.test(s)) {
    try {
      return BigInt(s);
    } catch {
      return null;
    }
  }
  return null;
}

function formatRawGenAmount(value, symbol = 'GEN') {
  const raw = parseBigNumberish(value);
  if (raw === null) return '—';
  const negative = raw < 0n;
  const abs = negative ? -raw : raw;
  const whole = Number(abs / 1000000000000000000n);
  const frac = Number((abs % 1000000000000000000n) / 10000000000000000n);
  const composed = whole + (frac / 100);
  return `${negative ? '-' : ''}${formatCompactNumber(composed, { minimumFractionDigits: composed >= 100 ? 0 : 2, maximumFractionDigits: 2 })} ${symbol}`;
}

function formatRawTokenless(value) {
  const raw = parseBigNumberish(value);
  if (raw === null) return '—';
  const negative = raw < 0n;
  const abs = negative ? -raw : raw;
  const whole = Number(abs / 1000000000000000000n);
  const frac = Number((abs % 1000000000000000000n) / 10000000000000000n);
  const composed = whole + (frac / 100);
  return `${negative ? '-' : ''}${formatCompactNumber(composed, { minimumFractionDigits: composed >= 100 ? 0 : 2, maximumFractionDigits: 2 })}`;
}

function pickFirst(obj, ...keys) {
  for (const key of keys) {
    const value = obj?.[key];
    if (value !== null && value !== undefined && value !== '') return value;
  }
  return null;
}

function parseDateValue(value) {
  if (!value) return null;
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function addSeconds(date, seconds) {
  if (!date || !Number.isFinite(Number(seconds))) return null;
  return new Date(date.getTime() + (Number(seconds) * 1000));
}

function formatUtc(value) {
  const date = parseDateValue(value);
  if (!date) return '—';
  return new Intl.DateTimeFormat('en-GB', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    timeZone: 'UTC',
    timeZoneName: 'short',
  }).format(date);
}

function formatDurationSeconds(value) {
  const n = Number(value);
  if (!Number.isFinite(n) || n < 0) return '—';
  const days = Math.floor(n / 86400);
  const hours = Math.floor((n % 86400) / 3600);
  const minutes = Math.floor((n % 3600) / 60);
  const parts = [];
  if (days) parts.push(`${days}d`);
  if (hours || days) parts.push(`${hours}h`);
  parts.push(`${minutes}m`);
  return `${parts.join(' ')} (${formatCompactNumber(n, { maximumFractionDigits: 0 })}s)`;
}

function detectTokenSymbol(...values) {
  for (const value of values) {
    if (typeof value !== 'string') continue;
    const match = value.trim().match(/[A-Za-z][A-Za-z0-9_-]*$/);
    if (match) return match[0];
  }
  return 'GEN';
}

function formatCompactNumber(value, options = {}) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return '—';
  const n = Number(value);
  return new Intl.NumberFormat('en-US', {
    minimumFractionDigits: options.minimumFractionDigits ?? (Math.abs(n) >= 100 ? 0 : 2),
    maximumFractionDigits: options.maximumFractionDigits ?? (Math.abs(n) >= 100 ? 2 : 4),
  }).format(n);
}

function formatTokenAmount(value, symbol = 'GEN') {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return '—';
  const n = Number(value);
  const formatted = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: n >= 100 ? 0 : 2,
    maximumFractionDigits: n >= 100 ? 2 : 4,
  }).format(n);
  return `${formatted} ${symbol}`;
}

function formatPercent(value) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return '—';
  return `${Number(value).toFixed(2)}%`;
}

function formatStatus(status) {
  switch (status) {
    case 'active':
      return 'Active';
    case 'quarantined':
      return 'Quarantined';
    case 'banned':
      return 'Banned';
    case 'pending':
      return 'Pending';
    default:
      return 'Unknown';
  }
}

function yesNo(value) {
  if (value === true) return 'Yes';
  if (value === false) return 'No';
  return '—';
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function fetchValidatorInfo(client, address) {
  let lastError = null;
  for (let attempt = 1; attempt <= 3; attempt += 1) {
    try {
      return await client.getValidatorInfo(address);
    } catch (error) {
      lastError = error;
      if (attempt < 3) {
        await sleep(150 * attempt);
      }
    }
  }
  return {
    address,
    identity: { moniker: address },
    live: null,
    banned: null,
    pendingDeposits: [],
    pendingWithdrawals: [],
    __error: lastError instanceof Error ? lastError.message : String(lastError),
  };
}

function deriveStatus(address, info, activeSet, quarantinedSet, bannedSet, pendingCount) {
  const key = String(address || '').toLowerCase();
  if (bannedSet.has(key) || info?.banned === true) return 'banned';
  if (quarantinedSet.has(key)) return 'quarantined';
  if (activeSet.has(key) || info?.live === true) return 'active';
  if (pendingCount > 0) return 'pending';
  return 'unknown';
}

function normalizeValidatorRow(address, info, status, activeStakeTotal, activeSet) {
  const identity = info?.identity || {};
  const pendingDeposits = Array.isArray(info?.pendingDeposits) ? info.pendingDeposits : [];
  const pendingWithdrawals = Array.isArray(info?.pendingWithdrawals) ? info.pendingWithdrawals : [];
  const pendingCount = sumCounts(pendingDeposits.length, pendingWithdrawals.length);
  const selfStakeValue = parseAmount(info?.vStake);
  const delegatedStakeValue = parseAmount(info?.dStake);
  const totalStakeValue = (selfStakeValue || 0) + (delegatedStakeValue || 0);
  const symbol = detectTokenSymbol(info?.vStake, info?.dStake);
  const isActive = activeSet.has(String(address || '').toLowerCase()) || info?.live === true;
  const votingPowerValue = isActive && activeStakeTotal > 0 && totalStakeValue >= 0
    ? (totalStakeValue / activeStakeTotal) * 100
    : null;
  const moniker = String(identity.moniker || '').trim();
  const displayName = moniker || address;

  return {
    address,
    moniker: moniker || address,
    validator: displayName,
    owner: info?.owner || '',
    operator: info?.operator || '',
    website: identity.website || '',
    logo_uri: identity.logoUri || identity.logo || identity.avatar || identity.image || '',
    description: identity.description || identity.details || '',
    self_stake: formatTokenAmount(selfStakeValue, symbol),
    self_stake_value: selfStakeValue,
    delegated: formatTokenAmount(delegatedStakeValue, symbol),
    delegated_value: delegatedStakeValue,
    total_stake: formatTokenAmount(totalStakeValue, symbol),
    total_stake_value: totalStakeValue,
    token_symbol: symbol,
    voting_power: formatPercent(votingPowerValue),
    voting_power_value: votingPowerValue,
    pending: pendingCount ? String(pendingCount) : '',
    pending_count: pendingCount,
    live: yesNo(info?.live),
    live_raw: info?.live,
    shares: info?.vShares != null ? String(info.vShares) : '—',
    v_shares: info?.vShares != null ? String(info.vShares) : '—',
    d_shares: info?.dShares != null ? String(info.dShares) : '—',
    status,
    status_raw: formatStatus(status),
    is_address_name: !moniker,
  };
}

function normalizeEpoch(info) {
  const data = toSerializable(info || {});
  const validatorMinStake = pickFirst(data, 'validatorMinStake', 'validatorMinStakeFormatted');
  const delegatorMinStake = pickFirst(data, 'delegatorMinStake', 'delegatorMinStakeFormatted');
  const inflation = pickFirst(data, 'inflation') || formatRawGenAmount(pickFirst(data, 'inflationRaw'));
  const claimed = pickFirst(data, 'totalClaimed') || formatRawGenAmount(pickFirst(data, 'totalClaimedRaw'));
  const weight = pickFirst(data, 'totalWeightFormatted') || formatRawTokenless(pickFirst(data, 'totalWeight'));
  const minDurationRaw = pickFirst(data, 'epochMinDuration', 'minEpochDuration');
  const minDurationSeconds = parseAmount(minDurationRaw);
  const startedDate = parseDateValue(pickFirst(data, 'currentEpochStart', 'epochStart', 'startedAt'));
  const endsDateFromField = parseDateValue(pickFirst(data, 'currentEpochEnd', 'epochEnd', 'endsAt'));
  const nextEpochDate = parseDateValue(pickFirst(data, 'nextEpochEstimate', 'nextEpochAt', 'nextEpoch'));
  const derivedEnd = endsDateFromField || nextEpochDate || addSeconds(startedDate, minDurationSeconds);
  const derivedStart = startedDate || (nextEpochDate && Number.isFinite(Number(minDurationSeconds)) ? addSeconds(nextEpochDate, -Number(minDurationSeconds)) : null);

  return {
    current_epoch: pickFirst(data, 'currentEpoch', 'epoch') || '—',
    current_epoch_since: formatUtc(derivedStart),
    current_epoch_end: formatUtc(derivedEnd),
    next_epoch_in: formatUtc(nextEpochDate || derivedEnd),
    validators: pickFirst(data, 'activeValidatorsCount', 'validators', 'validatorCount') || '—',
    weight: weight || '—',
    inflation: inflation || '—',
    claimed: claimed || '—',
    min_epoch_duration: formatDurationSeconds(minDurationSeconds),
    validator_min_stake: validatorMinStake || '—',
    delegator_min_stake: delegatorMinStake || '—',
  };
}

function buildGovernance() {
  return {
    available: false,
    source: 'genlayer-js',
    proposals: '—',
    votes: '—',
    note: 'No public governance proposal / vote listing methods are documented in the current genlayer-js SDK docs.',
  };
}

function buildProfileRows(detail) {
  return [
    {
      key: 'moniker',
      label: 'Moniker',
      value: detail.moniker || '—',
      description: 'Public validator name shown in the dashboard.',
    },
    {
      key: 'address',
      label: 'Address',
      value: detail.address || '—',
      description: 'Primary validator address in the selected GenLayer network.',
      mono: true,
    },
    {
      key: 'owner',
      label: 'Owner',
      value: detail.owner || '—',
      description: 'Wallet that controls validator staking operations.',
      mono: true,
    },
    {
      key: 'operator',
      label: 'Operator',
      value: detail.operator || '—',
      description: 'Hot wallet or operator address used for validator operations.',
      mono: true,
    },
    {
      key: 'status',
      label: 'Status',
      value: detail.status_raw || 'Unknown',
      description: 'Current validator state derived from active, quarantine, ban, and pending signals.',
      badge: detail.status || 'unknown',
    },
    {
      key: 'voting_power',
      label: 'Voting power',
      value: detail.voting_power || '—',
      description: 'Validator share of total active stake in the current validator set.',
    },
    {
      key: 'total_stake',
      label: 'Total stake',
      value: detail.total_stake || '—',
      description: 'Combined self stake and delegated stake.',
    },
    {
      key: 'self_stake',
      label: 'Self stake',
      value: detail.v_stake || detail.self_stake || '—',
      description: 'Stake provided directly by the validator owner.',
    },
    {
      key: 'delegated_stake',
      label: 'Delegated stake',
      value: detail.d_stake || '—',
      description: 'Stake delegated to this validator by other participants.',
    },
    {
      key: 'validator_shares',
      label: 'Validator shares',
      value: detail.v_shares || '—',
      description: 'Self-stake shares tracked by the staking contract.',
    },
    {
      key: 'delegator_shares',
      label: 'Delegator shares',
      value: detail.d_shares || '—',
      description: 'Delegator shares tracked by the staking contract.',
    },
    {
      key: 'live',
      label: 'Live',
      value: yesNo(detail.live),
      description: 'Whether the validator is currently active in validator operations.',
    },
    {
      key: 'banned',
      label: 'Banned',
      value: yesNo(detail.banned),
      description: 'Whether the validator is banned from participation.',
    },
    {
      key: 'needs_priming',
      label: 'Needs priming',
      value: yesNo(detail.needs_priming),
      description: 'Shows whether validatorPrime() is needed for future participation.',
    },
    {
      key: 'primed_epoch',
      label: 'Primed epoch',
      value: detail.e_primed || '—',
      description: 'Epoch recorded for the latest validator priming state.',
    },
    {
      key: 'current_epoch',
      label: 'Current epoch',
      value: detail.current_epoch || '—',
      description: 'Epoch at the moment the validator profile was loaded.',
    },
    {
      key: 'pending_deposits',
      label: 'Pending deposits',
      value: detail.v_deposit || '—',
      description: 'Number of self-stake deposit operations waiting to be applied.',
    },
    {
      key: 'pending_withdrawals',
      label: 'Pending withdrawals',
      value: detail.v_withdrawal || '—',
      description: 'Number of self-stake withdrawal operations waiting to be claimed.',
    },
    {
      key: 'website',
      label: 'Website',
      value: detail.website || '—',
      description: 'Public website from validator identity.',
      link: true,
    },
    {
      key: 'twitter',
      label: 'Twitter',
      value: detail.twitter || '—',
      description: 'Twitter handle published in validator identity.',
    },
    {
      key: 'telegram',
      label: 'Telegram',
      value: detail.telegram || '—',
      description: 'Telegram handle published in validator identity.',
    },
    {
      key: 'github',
      label: 'GitHub',
      value: detail.github || '—',
      description: 'GitHub profile published in validator identity.',
    },
    {
      key: 'email',
      label: 'Email',
      value: detail.email || '—',
      description: 'Contact email published in validator identity.',
    },
    {
      key: 'description',
      label: 'Description',
      value: detail.description || '—',
      description: 'Free-form description from validator identity.',
      wide: true,
    },
  ];
}

async function buildDashboard(networkKey) {
  const network = normalizeNetwork(networkKey);
  const client = createClient({ chain: network.chain });

  const [epochInfo, activeValidators, quarantinedValidators, quarantinedDetailed, bannedValidators] = await Promise.all([
    client.getEpochInfo().catch(() => ({})),
    client.getActiveValidators().catch(() => []),
    client.getQuarantinedValidators().catch(() => []),
    typeof client.getQuarantinedValidatorsDetailed === 'function' ? client.getQuarantinedValidatorsDetailed().catch(() => []) : Promise.resolve([]),
    typeof client.getBannedValidators === 'function' ? client.getBannedValidators().catch(() => []) : Promise.resolve([]),
  ]);

  const bannedAddresses = (Array.isArray(bannedValidators) ? bannedValidators : []).map((item) => pickAddress(item)).filter(Boolean);
  const quarantinedDetailedAddresses = (Array.isArray(quarantinedDetailed) ? quarantinedDetailed : []).map((item) => pickAddress(item)).filter(Boolean);
  const addresses = Array.from(
    new Set([
      ...(Array.isArray(activeValidators) ? activeValidators : []),
      ...(Array.isArray(quarantinedValidators) ? quarantinedValidators : []),
      ...quarantinedDetailedAddresses,
      ...bannedAddresses,
    ].filter((item) => isAddress(item))),
  );

  const infoEntries = await Promise.all(addresses.map(async (address) => [address, await fetchValidatorInfo(client, address)]));
  const infoMap = new Map(infoEntries);
  const activeSet = new Set((Array.isArray(activeValidators) ? activeValidators : []).map((item) => String(item).toLowerCase()));
  const quarantinedSet = new Set((Array.isArray(quarantinedValidators) ? quarantinedValidators : []).map((item) => String(item).toLowerCase()));
  const bannedSet = new Set(bannedAddresses.map((item) => String(item).toLowerCase()));

  let activeStakeTotal = 0;
  for (const [address, info] of infoEntries) {
    const pendingDeposits = Array.isArray(info?.pendingDeposits) ? info.pendingDeposits : [];
    const pendingWithdrawals = Array.isArray(info?.pendingWithdrawals) ? info.pendingWithdrawals : [];
    const pendingCount = sumCounts(pendingDeposits.length, pendingWithdrawals.length);
    const status = deriveStatus(address, info, activeSet, quarantinedSet, bannedSet, pendingCount);
    if (status === 'active') {
      const selfStakeValue = parseAmount(info?.vStake) || 0;
      const delegatedStakeValue = parseAmount(info?.dStake) || 0;
      activeStakeTotal += selfStakeValue + delegatedStakeValue;
    }
  }

  const rows = addresses.map((address) => {
    const info = infoMap.get(address) || {};
    const pendingDeposits = Array.isArray(info?.pendingDeposits) ? info.pendingDeposits : [];
    const pendingWithdrawals = Array.isArray(info?.pendingWithdrawals) ? info.pendingWithdrawals : [];
    const pendingCount = sumCounts(pendingDeposits.length, pendingWithdrawals.length);
    const status = deriveStatus(address, info, activeSet, quarantinedSet, bannedSet, pendingCount);
    return normalizeValidatorRow(address, info, status, activeStakeTotal, activeSet);
  });

  const statusOrder = { active: 0, quarantined: 1, banned: 2, pending: 3, unknown: 4 };
  rows.sort((a, b) => {
    const byStake = (b.total_stake_value ?? 0) - (a.total_stake_value ?? 0);
    if (Math.abs(byStake) > 1e-9) return byStake;
    const byStatus = (statusOrder[a.status] ?? 9) - (statusOrder[b.status] ?? 9);
    if (byStatus !== 0) return byStatus;
    return String(a.validator || a.address).localeCompare(String(b.validator || b.address));
  });
  rows.forEach((row, index) => {
    row.index = index + 1;
  });

  const epoch = normalizeEpoch(epochInfo);
  const summary = {
    total: rows.length,
    active: rows.filter((row) => row.status === 'active').length,
    quarantined: rows.filter((row) => row.status === 'quarantined').length,
    banned: rows.filter((row) => row.status === 'banned').length,
    pending: rows.filter((row) => row.status === 'pending').length,
    unknown: rows.filter((row) => row.status === 'unknown').length,
  };

  const networkOverview = {
    network_name: network.label,
    validators_total: rows.length,
    active_validators: summary.active,
    quarantined_validators: summary.quarantined,
    banned_validators: summary.banned,
    pending_validators: summary.pending,
    unknown_validators: summary.unknown,
    active_stake_total: formatTokenAmount(activeStakeTotal, 'GEN'),
    epoch: epoch.current_epoch,
    updated_at: formatUtc(new Date()),
  };

  return {
    summary,
    epoch,
    governance: buildGovernance(),
    network_overview: networkOverview,
    validators: rows,
    network: network.slug,
    network_label: network.label,
    updated_at: formatUtc(new Date()),
  };
}

async function buildValidatorDetail(networkKey, address) {
  if (!isAddress(address)) {
    throw new Error('Invalid validator address');
  }

  const network = normalizeNetwork(networkKey);
  const client = createClient({ chain: network.chain });
  const info = await client.getValidatorInfo(address);
  const raw = toSerializable(info || {});
  const identity = raw.identity || {};
  const pendingDeposits = Array.isArray(raw.pendingDeposits) ? raw.pendingDeposits : [];
  const pendingWithdrawals = Array.isArray(raw.pendingWithdrawals) ? raw.pendingWithdrawals : [];
  const selfStakeValue = parseAmount(raw.vStake);
  const delegatedStakeValue = parseAmount(raw.dStake);
  const totalStakeValue = (selfStakeValue || 0) + (delegatedStakeValue || 0);
  const symbol = detectTokenSymbol(raw.vStake, raw.dStake);

  const detail = {
    address: raw.address || address,
    validator: raw.address || address,
    current_epoch: raw.currentEpoch || '—',
    moniker: identity.moniker || address,
    owner: raw.owner || '—',
    operator: raw.operator || '—',
    website: identity.website || '',
    logo_uri: identity.logoUri || identity.logo || identity.avatar || identity.image || '',
    description: identity.description || identity.details || '',
    twitter: identity.twitter || '',
    github: identity.github || '',
    email: identity.email || '',
    telegram: identity.telegram || '',
    v_stake: raw.vStake || '—',
    d_stake: raw.dStake || '—',
    total_stake: formatTokenAmount(totalStakeValue, symbol),
    total_stake_value: totalStakeValue,
    token_symbol: symbol,
    v_shares: raw.vShares != null ? String(raw.vShares) : '—',
    d_shares: raw.dShares != null ? String(raw.dShares) : '—',
    v_deposit: pendingDeposits.length ? String(pendingDeposits.length) : '0',
    v_withdrawal: pendingWithdrawals.length ? String(pendingWithdrawals.length) : '0',
    e_primed: raw.primedEpoch || '—',
    needs_priming: raw.needsPriming ?? null,
    live: raw.live ?? null,
    banned: raw.banned ?? null,
    self_stake_pending_deposits: pendingDeposits,
    self_stake_pending_withdrawals: pendingWithdrawals,
    raw,
    updated_at: formatUtc(new Date()),
    network: network.slug,
    network_label: network.label,
  };
  detail.profile_rows = buildProfileRows(detail);
  return detail;
}

async function main() {
  const [, , command, networkKey, maybeAddress] = process.argv;

  if (!command) {
    throw new Error('Usage: node genlayer_bridge.mjs <dashboard|validator-detail> <asimov|bradbury> [address]');
  }

  let payload;
  if (command === 'dashboard') {
    payload = await buildDashboard(networkKey);
  } else if (command === 'validator-detail') {
    payload = await buildValidatorDetail(networkKey, maybeAddress);
  } else {
    throw new Error(`Unknown command: ${command}`);
  }

  process.stdout.write(JSON.stringify(payload));
}

main().catch((error) => {
  const message = error instanceof Error ? error.message : String(error);
  process.stderr.write(message);
  process.exit(1);
});
