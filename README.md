# GenLayer Validators Dashboard

Dashboard for GenLayer validator data using `genlayer-js`.

## What changed

- separate pages for **Testnet Asimov** and **Testnet Bradbury**
- network switcher in the header
- backend data source moved to `genlayer-js` through a Node bridge
- validator drawer loads details from the currently selected network

## Routes

- `/dashboard/genlayer/validators/asimov`
- `/dashboard/genlayer/validators/bradbury`
- `/api/genlayer/validators/asimov`
- `/api/genlayer/validators/bradbury`
- `/api/genlayer/validators/asimov/<address>`
- `/api/genlayer/validators/bradbury/<address>`

## Install

```bash
pip install -r requirements.txt
npm install
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open:

```text
http://127.0.0.1:8000/dashboard/genlayer/validators/asimov
```

## Notes

The Python backend calls `app/node_bridge/genlayer_bridge.mjs`, which uses:

- `createClient`
- `testnetAsimov`
- `testnetBradbury`
- `getEpochInfo`
- `getActiveValidators`
- `getQuarantinedValidators`
- `getBannedValidators`
- `getValidatorInfo`

If `node_modules` is missing, run `npm install` in the project root first.
