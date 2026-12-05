"""Well-known Solana addresses and the thresholds used by the checks.
All thresholds live here so the rules are easy to read and change."""

SOL_MINT = "So11111111111111111111111111111111111111112"
LAMPORTS_PER_SOL = 1_000_000_000

SPL_TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"

# Accounts whose tokens can't be sold by a person.
BURN_OWNERS = {
    "1nc1nerator11111111111111111111111111111111",
    "11111111111111111111111111111111",
}

# Program authorities that hold pool vaults for many pools at once.
KNOWN_POOL_AUTHORITIES = {
    "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1": "Raydium AMM v4 authority",
    "GpMZbSM2GgvTKHJirzeGfMFoaZ8UR2X7F4v8vHTvxFbL": "Raydium CPMM authority",
}

# Holder concentration (share of total supply, pools and burns excluded)
TOP_WALLET_HIGH_PCT = 10.0
TOP10_HIGH_PCT = 30.0
TOP10_MEDIUM_PCT = 15.0

# Pool depth (USD)
THIN_POOL_HIGH_USD = 10_000
THIN_POOL_MEDIUM_USD = 50_000

# LP control (share of LP supply held by a single wallet)
LP_WALLET_CRITICAL_PCT = 50.0
LP_WALLET_HIGH_PCT = 10.0

# Round-trip cost at the user's size (percent of SOL spent)
EXIT_CRITICAL_PCT = 50.0
EXIT_HIGH_PCT = 25.0
EXIT_MEDIUM_PCT = 10.0

# Token-2022 transfer fee (basis points)
TRANSFER_FEE_HIGH_BPS = 500  # 5%
