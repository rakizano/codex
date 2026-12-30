"""Jupiter : cotation (/quote) pour l'audit et le paper trading. Les instructions de
swap ne sont demandées que par `live.executor` en mode LIVE confirmé. Rien n'est signé ici."""
from __future__ import annotations

import time

import httpx

from .base import ApiClient, TokenBucket

BASE = "https://lite-api.jup.ag/swap/v1"
SOL_MINT = "So11111111111111111111111111111111111111112"
LAMPORTS_PER_SOL = 1_000_000_000


class Jupiter:
    def __init__(self, client: httpx.AsyncClient | None = None, rate_per_min: float = 50, **kw):
        self.api = ApiClient(BASE, TokenBucket(rate_per_min, 60, burst=5), client, **kw)
        self.journal = None             # mesure seule : reçoit chaque devis, ne le modifie jamais

    async def quote(self, input_mint: str, output_mint: str, amount: int, slippage_bps: int = 300,
                    urgent: bool = False, motif: str | None = "analyse",
                    trace: dict | None = None, essais: int | None = None) -> dict | None:
        demande, trace = time.time(), {} if trace is None else trace
        data = await self.api.request("GET", "/quote", urgent=urgent, trace=trace, essais=essais, params={
            "inputMint": input_mint, "outputMint": output_mint,
            "amount": str(int(amount)), "slippageBps": str(int(slippage_bps))})
        q = data if isinstance(data, dict) and data.get("outAmount") else None
        if self.journal is not None and motif:
            self.journal(input_mint, output_mint, amount, slippage_bps, q, trace, demande, motif)
        return q

    async def roundtrip(self, mint: str, size_sol: float, slippage_bps: int = 300) -> tuple[dict | None, dict | None]:
        """SOL -> jeton -> SOL : détecte honeypots / taxes cachées sans rien signer."""
        lamports = int(size_sol * LAMPORTS_PER_SOL)
        buy = await self.quote(SOL_MINT, mint, lamports, slippage_bps)
        if not buy:
            return None, None
        sell = await self.quote(mint, SOL_MINT, int(buy["outAmount"]), slippage_bps)
        return buy, sell

    async def sell_value_sol(self, mint: str, token_amount: int, slippage_bps: int = 300) -> float | None:
        """Valeur de sortie actuelle d'une position simulée. Prioritaire sur les devis des analyses."""
        q = await self.quote(mint, SOL_MINT, token_amount, slippage_bps, urgent=True, motif="position")
        return int(q["outAmount"]) / LAMPORTS_PER_SOL if q else None

    async def swap_instructions(self, quote: dict, user_pubkey: str) -> dict | None:
        """Instructions brutes du swap, pour composer soi-même la transaction
        (ajout du pourboire Jito et du compte jitodontfront)."""
        data = await self.api.request("POST", "/swap-instructions", json={
            "quoteResponse": quote, "userPublicKey": user_pubkey,
            "wrapAndUnwrapSol": True, "dynamicComputeUnitLimit": True,
        })
        return data if isinstance(data, dict) and data.get("swapInstruction") else None

    async def aclose(self) -> None:
        await self.api.aclose()
