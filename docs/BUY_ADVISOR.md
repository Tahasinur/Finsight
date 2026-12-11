# "Should I Buy This?": how the verdict is decided

The verdict comes from four checks, each Pass, Watch or Fail, on figures from the person's own ledger
and the balance they enter. There is no learned model in this step, so every result can be traced.
The limits are constants at the top of `services/advisors.py`.

| Check | Watch when | Fail when | Reason |
|---|---|---|---|
| Share of available balance | price is more than 20% of it | price is more than 100% of it | A large one-off share of ready cash is worth a second look; more than all of it cannot be paid |
| Safety buffer afterwards | under 3 months of recorded spending would remain | under 1 month | A common rule of thumb is to keep several months of spending in reserve |
| Time to earn it back | more than 1 month of the latest surplus | more than 3 months | Shows how long the purchase sets the person back |
| Repayment risk | the Risk Score is above the average card holder | the Risk Score is above its warning line | Uses the Risk Score model; "not set" when none has been calculated |

## Verdict

1. **No** if the price is above the balance (first check fails) or three checks fail.
2. **Better Wait** if any one or two checks fail.
3. **Cautious Yes** if there are no failures but at least one Watch.
4. **Strong Yes** if every check passes.

An alternative lower price is suggested by repeating the checks at 85, 70, 55, 40 and 25% of the price.

## Status

The limits are the team's starting choices and have **not been validated** against real decisions.
They are listed in the roadmap (T4) for the team to confirm or change. Educational guidance, not financial advice.
