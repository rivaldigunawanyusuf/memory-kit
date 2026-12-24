# Storage

- Orders live in memory and are written to one JSON file when the program closes. A database was turned down, see turned down.
- The file is written next to the old one and then renamed, so a power cut leaves the old file whole.
- A copy goes to the second disk at 13:00 and at 22:00.
- Keep orders for seven years, the tax office asks for them.
- Personal data of a cafe that leaves is removed after one year, the order itself stays.
- The file has a version number on top. Raise it when the form changes and keep reading the older one.
- It is about 6 MB a year. Speed is not a problem before 2030.
- Never sort the file by customer. Joost compares two days by hand and needs the order of creation.
- A second program window must not open the same file. The first one holds a lock file.
- Restore was tested on 2026-08-19 and took 20 minutes.
