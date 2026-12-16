# ristretto_test_app

A minimal Frappe app that exists only so frappe_ristretto's tests have DocTypes to work with. It is installed on the CI test site and is never published.

| DocType | Purpose |
| --- | --- |
| Ristretto Test Note | A plain DocType. Website Manager can read it but not write it, for permission tests. |
| Ristretto Test Order | A DocType with a child table |
| Ristretto Test Order Item | The child table of Ristretto Test Order |
| Ristretto Test Settings | A Single |
