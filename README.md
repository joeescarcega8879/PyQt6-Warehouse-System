# PyQt6 Warehouse System

Desktop mini-ERP/warehouse app built with Python + PyQt6 using an MVP architecture. Data lives on the LFS server (one database per customer) and is accessed through its HTTPS API; authentication, role permissions (RBAC) and audit logging are enforced on the server.

![Python](https://img.shields.io/badge/Python-97.7%25-blue.svg)
![PyQt6](https://img.shields.io/badge/PyQt6-Desktop-orange.svg)

---

## Features

- Login against the server (Argon2id, lockout after 5 failures); first start creates the company admin
- Password complexity validation; temporary passwords must be changed at first login
- Session timeout for security
- Role-based access control (RBAC) with 5 roles: admin, supervisor, leader, operator, viewer
- Audit trail for all critical operations
- Materials, suppliers, production lines, supplier receipts, and production request management
- Production request workflow: draft → submitted → approved / rejected, plus cancel and deactivate
- Material stock kept in sync with supplier receipts (database trigger)
- Dashboard with KPIs, pending approvals and recent receipts
- Audit trail viewer with filters and CSV export
- Light UI in Spanish: dark sidebar navigation, IBM Plex fonts (bundled), role-aware menus

---

## Quick Start

The customer only installs the app (Windows installer from GitHub Actions) and enters the
license key on first start. Nothing else to configure: no database, no `.env`.

For development:

```bash
pip install -r requirements.txt -r requirements-dev.txt
python main_application.py            # uses the production API by default
LFS_URL=http://127.0.0.1:8000 python main_application.py   # or a local LFS API
pytest tests/
```

---

## License (LFS)

The app requires a license from the LFS service (`https://api.licencesfservices.borderbyte.com.mx`).
On first start it asks for the license key (`lfs_live_…` or `lfs_trial_…`); the refresh token is
kept in the OS keychain (Windows Credential Manager). Every minute it checks the license in the
background and closes if it was revoked or expired.

| File | Purpose |
|---|---|
| `src/licensing/lfs_client.py` | Copy of the LFS reference client (do not edit here) |
| `src/licensing/lfs_jwt_public.pem` | Public key that verifies the server's tokens (not secret) |
| `src/licensing/config.py` | Server URL (`LFS_URL` env var overrides it), app name and version |

## Windows installer

`.github/workflows/build-windows.yml` runs the tests, builds the app with PyInstaller and the
installer with Inno Setup (`packaging/warehouse.iss`) on every push to `main`. Download it from
the run's **Artifacts** in the Actions tab. Bump `APP_VERSION` in `src/licensing/config.py` for a
new version.

To publish a version for customers, push a tag `vX.Y.Z` (matching `APP_VERSION`): the workflow
creates a GitHub Release with the installer. The public download link always points to the latest one:
<https://github.com/joeescarcega8879/PyQt6-Warehouse-System/releases/latest/download/WarehouseSystem-Setup.exe>

---

## Configuration

Optional environment variables (`.env` is only for development):

| Variable | Description | Default |
|---|---|---|
| `LFS_URL` | LFS API base URL | `https://api.licencesfservices.borderbyte.com.mx` |
| `SESSION_TIMEOUT_MINUTES` | Inactivity timeout in minutes | `30` |
| `PASSWORD_MIN_LENGTH` | Minimum password length (the server enforces 8) | `8` |

---

## Project Structure

```
PyQt6-Warehouse-System/
├── main_application.py      # Entry point + navigation controller
├── src/
│   ├── api/                 # HTTP client for /v1/almacen (license + user session)
│   ├── licensing/           # LFS license: activation, renewal, closes when revoked
│   ├── models/              # Data layer: calls the API, returns the same shapes as before
│   ├── presenters/          # Business logic (MVP Presenter)
│   ├── views/               # UI layer (PyQt6 widgets built in code)
│   │   ├── components.py    # Shared widgets: cards, chips, inputs, switch, tables
│   │   └── sidebar.py       # Navigation sidebar
│   ├── domain/              # Business rules (permissions, audit, password policy)
│   ├── common/              # Shared utilities (session, status bar, formatting)
│   ├── assets/              # QSS theme (styles.css), SVG indicators, IBM Plex fonts (OFL)
│   └── config/              # Settings (dotenv) + logger config
├── tests/                   # Unit tests (pytest)
├── packaging/               # Inno Setup script, icon and installer images
├── logs/                    # Rotating log files (app_YYYYMMDD.log)
├── .env.example             # Environment template
└── requirements.txt
```

---

## Architecture

MVP (Model-View-Presenter):

- **Model** — `src/models/`: API access only (`src/api`), returns `tuple[bool, str|None]` or `list[dict]`; dates as `QDateTime`
- **View** — `src/views/`: PyQt6 widgets built in code, passive — emits signals only. Styling lives in `src/assets/styles.css`; views set dynamic properties (`variant`, `role`, `card`, `chip`) that the stylesheet selects on. Colors and labels are in `src/common/theme.py`, icons in `src/common/icons.py`.
- **Presenter** — `src/presenters/`: business logic, connects view signals to model calls
- **Domain** — `src/domain/`: pure policies (permissions, password rules, rate limiting)
- **Common** — `src/common/`: shared utilities (session manager, status bar, formatting)

All module presenters inherit from `BasePresenter`. Permissions are checked again by the server on every request.

---

## Testing

```bash
pytest tests/                        # Run all tests
pytest tests/ --cov                  # With coverage report
pytest tests/unit/models/ -v         # Specific module, verbose
```

---

## Author

Joe Escarcega

## Support

Report issues: https://github.com/joeescarcega8879/PyQt6-Warehouse-System/issues
