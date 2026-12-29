# Engine contracts

This is an integration boundary only. It is not a functional VPN core.

The final implementation must provide adapters around the already-audited MLM engine/service code and selectively imported Bridge logic. Keep engine IDs unique and make the single TUN/VpnService coordinator the only component allowed to start or stop VPN sessions.
