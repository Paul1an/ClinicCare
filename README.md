# ClinicCare — fixed standalone build

## What changed
- Replaced server-dependent persistence with SQLite (`cliniccare.db`).
- Loads existing records at startup and writes changes to SQLite.
- Uses a per-user application-data folder; no XAMPP, MySQL server, or phpMyAdmin is required.
- Implements consultation PDF and CSV report exports.
- PDF export opens in the system's default PDF viewer, where the user can print.
- Adds a SQLite online-backup action in Reports.

## Local data location
On Windows: `%LOCALAPPDATA%\\ClinicCare\\cliniccare.db`

Generated documents and backups are stored in:
`%LOCALAPPDATA%\\ClinicCare\\Documents\\`

The app creates these folders automatically. Back up the database regularly and keep backups in a secure location because clinic records may contain sensitive personal information.

## Run from source (Windows)
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Run:
   ```powershell
   py -m venv .venv
   .venv\\Scripts\\activate
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   python ClinicCare.py
   ```

## Build a Windows executable
Install dependencies, then run:
```powershell
flet pack ClinicCare.py --name ClinicCare
```
The packaged executable is normally placed under `dist`. Test it on a clean Windows user account before distributing it. Keep `cliniccare_storage.py` beside the source when running from source; PyInstaller includes imported Python modules when building.

## Important limitations
- SQLite is designed for a single-machine/local installation. It is not a shared multi-computer clinic database.
- Existing records in another MySQL database are not imported automatically. Export and migrate those records separately before replacing an existing deployment.
- The current sample app retains its original demo accounts and plaintext password handling. Change/remove demo credentials and implement password hashing plus proper authorization before using real patient information.
- This is an academic/demo application, not a validated clinical records system. Apply appropriate privacy, access-control, retention, backup, and security requirements before any real-world use.
