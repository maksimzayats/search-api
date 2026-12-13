"""Long private mandates and amortization tables."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from tools.advisor_book.pdf import render
from tools.advisor_book.records import File, Page, Person, Row, rows


def _allocation(*, equity: int, cash: int) -> Page:
    return [
        ["#2   Strategic allocation"],
        [
            (
                "The percentages below apply to the managed account at the close of each quarter. "
                "Include accrued interest and settled cash. Show money in transit separately."
            )
        ],
        ["Asset class", "Target weight", "Permitted range"],
        ["World equities", f"{equity}%", f"{equity - 5}% to {equity + 5}%"],
        [
            "Investment grade bonds",
            f"{100 - equity - cash}%",
            f"{95 - equity - cash}% to {105 - equity - cash}%",
        ],
        ["Cash and bills", f"{cash}%", f"{cash - 5}% to {cash + 5}%"],
        ["#Selecting holdings"],
        [
            (
                "Use broad pooled funds for overseas markets. Compare the ongoing charge, the "
                "dealing spread and the cost of converting income before selecting a share class. "
                "A fund with a low charge may be expensive to sell in small amounts."
            )
        ],
        [
            (
                "For a direct bond, file the issuer rating and next redemption date. Record an "
                "early redemption option in the maturity report. Treat undated securities as "
                "equities for the band test."
            )
        ],
        ["#When a band is crossed"],
        [
            (
                "Apply subscriptions to the shortfall first. Where that leaves a breach, prepare "
                "a list of sales by tax lot with estimated costs and the resulting weights. "
                "The client must agree to any temporary exception in writing."
            )
        ],
        ["Measurement", "Quarter end, after fees"],
        ["Tolerance", "Five percentage points"],
        ["Escalation", "Within two working days of review"],
    ]


def _risk(*, restriction: str, equity: int) -> Page:
    return [
        ["#3   Risk limits and stress review"],
        [restriction],
        ["#Illustrative losses"],
        [
            (
                "The table shows the fall in the whole account if only the equity sleeve moves. "
                "The calculation uses the target weight and a starting balance of 100,000 in "
                "the reporting currency. It excludes distributions, fees and currency changes."
            )
        ],
        ["Equity decline", "Loss on account", "Remaining balance"],
        *[
            [f"{shock}%", f"{equity * shock * 10:,}", f"{100000 - equity * shock * 10:,}"]
            for shock in (10, 20, 35, 50)
        ],
        [
            (
                "In the annual review, repeat the exercise with the actual holdings. Run a second "
                "scenario in which longer bonds fall at the same time. Show the next two scheduled "
                "withdrawals against cleared cash before assuming a sale."
            )
        ],
        ["#Trading restrictions"],
        [
            (
                "No margin lending, short sales or borrowing against the portfolio. A pooled fund "
                "may hedge currency exposure within its published mandate. Record the cost of "
                "the hedge in the fund comparison."
            )
        ],
        [
            (
                "A downgrade below investment grade triggers an immediate review. Contact the "
                "client before selling into a market with a single quoted price. Keep both the "
                "original dealing note and the reasons for any delay."
            )
        ],
    ]


def _custody(*, currency: str) -> Page:
    return [
        ["#4   Custody, dealing and charges"],
        [
            (
                "Clover Quay Custody holds assets in a nominee account and sends a statement "
                "directly to the client. The adviser can place orders within this mandate. "
                "Transfers to another person require separate instructions to the custodian."
            )
        ],
        ["#Annual charges on managed assets"],
        ["Fee", "Rate", "Charged by"],
        ["Advice", "0.45%", "Rowan Arch Advisory"],
        ["Custody", "0.12%", "Clover Quay"],
        ["Dealing", "At cost", "Executing broker"],
        [
            (
                f"On a constant balance of {currency} 100,000 the annual advice fee is 450 and "
                "custody costs 120. Both accrue daily and are collected quarterly in arrears. "
                "On closure the final invoice covers only the days before transfer."
            )
        ],
        [
            (
                "Fund operating expenses are reflected in the unit price. The annual cost report "
                "must show these expenses separately so that a switch between share classes can "
                "be compared on the same basis."
            )
        ],
        ["#Conflicts"],
        [
            (
                "Where more than one broker quotes, record both prices and expected settlement "
                "dates. Return any dealing rebate to the account. Disclose a personal connection "
                "with a manager before presenting the fund for approval."
            )
        ],
        [
            (
                "If the custody statement differs from the review pack, suspend the affected trade "
                "and obtain the broker confirmation. Reconcile units before "
                "comparing market values."
            )
        ],
    ]


def _mandate(*, owner: Person, terms: Row) -> File:
    goal, year, equity, cash, context, reserve, restriction, instruction = terms
    document = File(
        owner=owner,
        kind="investment_policy",
        title=f"Investment policy statement · {goal}",
        facts=f"{goal}, {equity}% equities. {instruction}",
    )
    first: Page = [
        ["#1   Client instructions"],
        [owner.name, owner.address],
        ["Effective date", "15 January 2026"],
        ["Reporting currency", owner.currency],
        ["Planning horizon", f"Through December {year}"],
        ["Mandate", "Individual discretionary account"],
        ["#Purpose"],
        [context],
        ["#Liquidity"],
        [reserve],
        [
            (
                "Check the cash forecast against the custody statement before "
                "investing new receipts. "
                "An amount reserved for a known payment takes priority over the target allocation. "
                "Record the date when each restriction can be lifted."
            )
        ],
        ["#Scope of review"],
        [
            (
                "The adviser monitors this account against the agreed spending plan. Assets held "
                "elsewhere are listed for context at the valuation supplied by the client. "
                "The adviser has no authority to trade in those accounts."
            )
        ],
        ["Next review", "January 2027, or earlier at the client's request"],
    ]
    return render(
        document=document,
        pages=[
            first,
            _allocation(equity=int(equity), cash=int(cash)),
            _risk(restriction=restriction, equity=int(equity)),
            _custody(currency=owner.currency),
            _diary(owner=owner, instruction=instruction),
        ],
    )


def _diary(*, owner: Person, instruction: str) -> Page:
    return [
        ["#5   Reporting and review diary"],
        ["Deliverable", "Frequency", "Responsible party"],
        ["Cash and positions", "Monthly", "Custodian"],
        ["Performance", "Quarterly", "Adviser"],
        ["Fee statement", "Annually and on closure", "Adviser"],
        [
            (
                "Measure performance after fees in the reporting currency. Show contributions and "
                "withdrawals with their dates. Compare the time-weighted return with a blend of "
                "global shares, domestic bonds and overnight cash at the weights on page 2."
            )
        ],
        ["#Standing instruction"],
        [instruction],
        ["#Changes to this agreement"],
        [
            (
                "At each review confirm the spending dates, other sources of "
                "income and any changes "
                "to the account holder's circumstances. Send the client a dated record of agreed "
                "changes. Retain the previous schedule with the signed copy."
            )
        ],
        [
            (
                "Either party may end the mandate by written notice. Cancel unfilled orders and "
                "report all unsettled trades before releasing the final valuation. A transfer of "
                "securities requires matching registration details at the receiving firm."
            )
        ],
        ["Agreed electronically", f"{owner.name} · 15 January 2026"],
        ["Countersigned", "Rowan Arch Advisory · Portfolio desk"],
    ]


def _round(*, amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _schedule(*, principal: Decimal, rate: Decimal) -> Page:
    months = 120
    instalment = _round(amount=principal * rate / (1 - (1 + rate) ** -months))
    balance = principal
    schedule = []
    for month in range(months):
        due = date(2026 + month // 12, month % 12 + 1, 15)
        interest = _round(amount=balance * rate)
        paid = instalment if month < months - 1 else balance + interest
        capital = paid - interest
        balance -= capital
        schedule.append(
            [
                due.isoformat(),
                f"{paid:,.2f}",
                f"{interest:,.2f}",
                f"{capital:,.2f}",
                f"{balance:,.2f}",
            ]
        )
    return schedule


def _loan(*, owner: Person, terms: Row) -> File:
    purpose, amount, basis_points, works = terms
    rate = Decimal(basis_points) / 100
    schedule = _schedule(principal=Decimal(amount), rate=rate / 1200)
    document = File(
        owner=owner,
        kind="loan_schedule",
        title=f"Repayment schedule · {purpose}",
        facts=f"{works}, {rate}% fixed",
    )
    pages: list[Page] = [
        [
            ["#Fenbridge Lending   /   Fixed instalments"],
            [owner.name, owner.address],
            ["Advance on 15 Dec 2025", f"{owner.currency} {int(amount):,}   ·   {works}"],
            [
                "Interest basis",
                f"{rate}% nominal per year divided by twelve, on the opening balance",
            ],
            ["Due date", "Payment", "Interest", "Principal", "Balance"],
            *schedule[start : start + 24],
            [
                (
                    "Amounts are shown in the currency of the advance. The last instalment "
                    "absorbs "
                    "rounding differences. This projection assumes each payment arrives when due."
                )
            ],
            [
                (
                    "An extra payment reduces outstanding capital on receipt. Request a revised "
                    "schedule before changing the standing order. This table does not confirm "
                    "payments."
                )
            ],
        ]
        for start in range(0, len(schedule), 24)
    ]
    return render(document=document, pages=pages)


def plans(*, clients: dict[int, Person]) -> list[File]:
    """Issue six investment policies and ten ten-year loans."""
    return [
        *[
            _mandate(owner=clients[int(number)], terms=terms)
            for number, *terms in rows(filename="mandates.txt")
        ],
        *[
            _loan(owner=clients[int(number)], terms=terms)
            for number, *terms in rows(filename="loans.txt")
        ],
    ]
