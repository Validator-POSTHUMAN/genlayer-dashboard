# GenLayer Validators Dashboard

A minimal dashboard for viewing **GenLayer** validators.

## Features

- GenLayer validators list
- summary by status:
  - total
  - active
  - quarantined
  - banned
  - pending
- epoch information block
- search and status filter
- validator detail drawer on row click
- lazy-loaded validator details
- cached list and cached detail responses
- safe execution of only allowed GenLayer CLI commands

## Data Source

The dashboard uses the local GenLayer CLI:

```bash
/usr/bin/genlayer staking validators --all --network testnet-asimov
/usr/bin/genlayer staking epoch-info --network testnet-asimov
/usr/bin/genlayer staking validator-info <address> --debug --network testnet-asimov
```

## Requirements

- Python 3.10+
- GenLayer CLI installed at:
  - `/usr/bin/genlayer`
- access to `testnet-asimov`

## Installation

### 1. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 2. Verify GenLayer CLI


```bash 
/usr/bin/genlayer staking validators --all --network testnet-asimov
```

### 3. Create .env

```text
GENLAYER_NETWORK=testnet-asimov
GENLAYER_LIST_TTL=90
GENLAYER_DETAIL_TTL=180
```

### 4. Run the server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Open in browser

http://127.0.0.1:8000/dashboard/genlayer/validators

## Project Structure

```text
app/
  main.py
  genlayer_service.py
  routes/
    genlayer_validators.py
templates/
  genlayer_validators.html
requirements.txt
.env
```
## Security

- fixed CLI binary: /usr/bin/genlayer
- only whitelisted commands are allowed
- only testnet-asimov is allowed
- validator address is validated before CLI execution
- subprocess calls use timeout
- internal CLI errors are not fully exposed to the user


