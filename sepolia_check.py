import json
import urllib.request

BASE_SEPOLIA_RPC = "https://sepolia.base.org"
POOL_ADDRESS = "0x8bAB6d1b75f19e9eD9fCe8b9BD338844fF79aE27"
USER_ADDRESS = "0xb9dc750505904fb9aa7a1794f3d1121be8a0b1a3"

# Sélecteur Keccak-256 de getUserAccountData(address) = 0xbf92857c
# Encodage ABI standard : sélecteur (4 octets) + adresse paddée sur 32 octets (64 caractères hex)
CALL_DATA = "0xbf92857c" + USER_ADDRESS.lower().replace("0x", "").zfill(64)


def rpc_call(method: str, params: list):
    payload = json.dumps(
        {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    ).encode("utf-8")
    req = urllib.request.Request(
        BASE_SEPOLIA_RPC,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "AaveV3-Risk-Verifier/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        if "error" in body:
            raise RuntimeError(f"Erreur RPC : {body['error']}")
        return body["result"]


def verify_onchain_health_factor():
    # 1. Numéro de bloc courant
    block_hex = rpc_call("eth_blockNumber", [])
    block_number = int(block_hex, 16)

    # 2. Appel eth_call en lecture seule sur Pool.getUserAccountData(USER_ADDRESS)
    raw_hex = rpc_call(
        "eth_call",
        [{"to": POOL_ADDRESS, "data": CALL_DATA}, "latest"],
    )

    # Décodage ABI des 6 mots uint256 (64 caractères hex chacun après '0x')
    data = raw_hex.replace("0x", "")
    words = [int(data[i : i + 64], 16) for i in range(0, 6 * 64, 64)]
    (
        collateral_base,
        debt_base,
        avail_borrows_base,
        liq_threshold_bps,
        ltv_bps,
        hf_wad,
    ) = words

    # Conversion des unités natives Aave v3 :
    # Base USD = 1e8 | Basis Points = 1e4 | Health Factor (WAD) = 1e18
    collateral_usd = collateral_base / 1e8
    debt_usd = debt_base / 1e8
    avail_borrows_usd = avail_borrows_base / 1e8
    lt = liq_threshold_bps / 1e4
    max_ltv = ltv_bps / 1e4
    hf_onchain = hf_wad / 1e18

    print("=== VALIDATION ON-CHAIN AAVE V3 (BASE SEPOLIA) ===")
    print(f"Utilisateur                  : {USER_ADDRESS}")
    print(f"Bloc courant                 : {block_number}")
    print(f"Collatéral total             : {collateral_usd:,.4f} $")
    print(f"Dette totale                 : {debt_usd:,.4f} $")
    print(f"Capacité d'emprunt restante  : {avail_borrows_usd:,.4f} $")
    print(f"Max LTV / LT                 : {max_ltv:.2%} / {lt:.2%}")
    print("-" * 54)
    print(f"Health Factor Smart Contract : {hf_onchain:.6f}")

    if debt_usd > 0:
        hf_python = (collateral_usd * lt) / debt_usd
        diff = abs(hf_onchain - hf_python)
        print(f"Health Factor Modèle Python  : {hf_python:.6f}")
        print(f"Écart absolu                 : {diff:.2e}")


if __name__ == "__main__":
    verify_onchain_health_factor()