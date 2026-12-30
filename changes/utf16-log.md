bump: patch

- A log that was saved again as UTF-16, as `>` in Windows PowerShell 5 does, is read, and saved as UTF-8 before a new entry is added. Before, `log` and `stop` put a UTF-8 line at its end and exited with 0, and no entry in it could be read any more. A session file in UTF-16 is read too. Reason: found by running `log` on damaged copies of the file (testwright `badfile`).
