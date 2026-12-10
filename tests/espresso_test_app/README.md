# espresso_test_app

A minimal Frappe app that exists only so frappe-espresso's tests have DocTypes to work with. It is installed on the CI test site and is never published.

| DocType | Purpose |
| --- | --- |
| Espresso Test Note | A plain DocType. Website Manager can read it but not write it, for permission tests. |
| Espresso Test Order | A DocType with a child table |
| Espresso Test Order Item | The child table of Espresso Test Order |
| Espresso Test Settings | A Single |
