# Suggest a change

Corrections, missed mistakes and false alarms are all welcome.

**Never post real keys, customer data or a security problem in someone's live app.** If you found a problem in another company's app, tell that company in private.

## Something in the checklist is wrong

Open an issue with the check number, what should change, and a link to an **official** page that says so. We don't use blog roundups as proof.

## The scanner missed something, or flagged safe code

Open an issue with a few lines of **made-up** code that show it, and the framework you use.

## Changing the code yourself

1. Change `scan.py`. Keep it to Python's standard library, read-only and offline.
2. Add a test in `tests/test_scan.py` that fails without your change.
3. Run the tests and the score:

   ```bash
   python3 -m unittest discover tests
   python3 tests/score.py
   ```

4. If a score changes, update it in the README and in `tests/test_scan.py`. Don't remove a missed item to improve the score.
5. Open a pull request.

Fake keys must say `FAKE` and must not match a real key's format. Tests that need a realistic key build it while they run.
