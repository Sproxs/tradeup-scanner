"""Schritt 1 — Steam-Gebührenformel. Spezifikation: docs/PLAN.md, „Definitionen", Steam-Gebühr.

Absichtlich leer. Zu implementieren gegen tests/test_step01_fees.py.
Signaturen (Cent als int):

    fees_for_net(x_cent: int) -> int
        Summe beider Gebühren, die der Käufer zusätzlich zum Verkäufererlös x zahlt.

    buyer_price_from_net(x_cent: int) -> int
        Käuferpreis, wenn der Verkäufer x erhalten will.

    net_from_buyer_price(p_cent: int) -> int
        Größtes x mit buyer_price_from_net(x) <= p. 0, wenn kein solches x >= 1 existiert.
"""
