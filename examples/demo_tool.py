"""A fictional linter whose output uses ANSI colours; the README screenshots are made from it."""

print("\x1b[1mdemo-lint 1.4.0\x1b[0m  checking 3 files")
print("\x1b[32m  ok\x1b[0m       src/app.py")
print("\x1b[33mwarning\x1b[0m  src/db.py:12  unused import 'os'")
print("\x1b[31merror\x1b[0m    src/api.py:48  undefined name 'token'")
print("\x1b[2m1 error, 1 warning, 1 file clean\x1b[0m")
