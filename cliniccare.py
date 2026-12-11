import flet as ft
import csv
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from cliniccare_storage import (
    initialize as initialize_database,
    load_state as load_database_state,
    save_state as save_database_state,
    backup_database,
    database_path,
    documents_dir,
)

# ---------- theme ----------
MAROON = "#6B0F14"
DARK = "#4A0A0E"
CREAM = "#FFF4E0"
PAPER = "#FFFBF2"
GOLD = "#F5A623"
WHITE = "#FFFFFF"
MUTED = "#8A6A5A"
GREEN = "#2E7D32"
RED = "#C62828"

ALLOWED_DOMAINS = ("gmail.com", "yahoo.com", "proton.me", "proton.com", "outlook.com", "hotmail.com")
DOMAIN_MSG = "Only @gmail.com, @yahoo.com, @proton.me, @proton.com, @outlook.com, and @hotmail.com emails are accepted."


def valid_email(em):
    """True only for name@gmail.com, name@yahoo.com, name@proton.me, name@proton.com, name@outlook.com, name@hotmail.com."""
    em = (em or "").strip().lower()
    if em.count("@") != 1:
        return False
    local, domain = em.split("@")
    return bool(local) and " " not in local and domain in ALLOWED_DOMAINS


def valid_expiry(v):
    v = (v or "").strip()
    return (len(v) == 7 and v[4] == "-" and v[:4].isdigit() and v[5:].isdigit()
            and 1 <= int(v[5:]) <= 12)


# ---------- roles and permissions ----------
ROLES = ["Admin", "Staff", "Guest"]
PERMS = {
    "Admin": {"add_patient", "edit_patient", "consult_write", "edit_inventory", "manage_users"},
    "Staff": {"add_patient", "edit_inventory"},
    "Guest": set(),  # view only
}
PERM_TEXT = {
    "Admin": "Full access: patients, consultations, inventory, accounts, roles and signed-in accounts.",
    "Staff": "View everything, add patients, and add or edit inventory.",
    "Guest": "View-only. Cannot add or edit anything.",
}
SESSIONS = {}  # signed-in sessions, shared by every device using this app


ICON = getattr(ft, "Icons", None) or getattr(ft, "icons")


def border_all(w, c):
    try:
        return ft.Border.all(w, c)
    except AttributeError:
        return ft.border.all(w, c)


def pad(l=0, t=0, r=0, b=0):
    return ft.Padding(left=l, top=t, right=r, bottom=b)


def T(text, size=12, color=DARK, bold=False, **kw):
    return ft.Text(
        str(text), size=size, color=color,
        weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL, **kw
    )


# ---------- seed data ----------
today = date.today()


def d(offset):
    return (today - timedelta(days=offset)).isoformat()


PATIENTS = [
    {"id": "2023-10482", "name": "Rene Baterbonia", "program": "BS Nursing", "dept": "College of Health",
     "age": 20, "sex": "Male", "contact": "0917 555 0142", "blood": "O+",
     "em_name": "Maria Baterbonia", "em_rel": "Mother", "em_contact": "0918 555 0199"},
    {"id": "2022-09310", "name": "Carla Mendoza", "program": "BS Education", "dept": "College of Education",
     "age": 21, "sex": "Female", "contact": "0920 555 0111", "blood": "A+",
     "em_name": "Jun Mendoza", "em_rel": "Father", "em_contact": "0921 555 0123"},
    {"id": "2024-11205", "name": "Luis Navarro", "program": "BS Engineering", "dept": "College of Engineering",
     "age": 19, "sex": "Male", "contact": "0905 555 0178", "blood": "B+",
     "em_name": "Ana Navarro", "em_rel": "Mother", "em_contact": "0906 555 0145"},
    {"id": "2021-08876", "name": "Joy Villanueva", "program": "BS Nursing", "dept": "College of Health",
     "age": 22, "sex": "Female", "contact": "0933 555 0190", "blood": "O-",
     "em_name": "Rey Villanueva", "em_rel": "Father", "em_contact": "0934 555 0102"},
]

INVENTORY = [
    {"name": "Paracetamol 500 mg", "unit": "tabs", "stock": 164, "reorder": 100, "expiry": "2027-03",
     "supplier": "Lotus Pharma Supply", "lot": "PCM-2026-114",
     "tx": [(d(1), "Dispensed", -2), (d(3), "Dispensed", -4), (d(8), "Restocked", 200)]},
    {"name": "Ibuprofen 200 mg", "unit": "tabs", "stock": 48, "reorder": 80, "expiry": "2027-01",
     "supplier": "MediCore Trading", "lot": "IBU-2026-072",
     "tx": [(d(2), "Dispensed", -2), (d(10), "Restocked", 100)]},
    {"name": "Cetirizine 10 mg", "unit": "tabs", "stock": 210, "reorder": 60, "expiry": "2027-06",
     "supplier": "Lotus Pharma Supply", "lot": "CET-2026-031", "tx": [(d(5), "Restocked", 250)]},
    {"name": "Amoxicillin 500 mg", "unit": "caps", "stock": 12, "reorder": 50, "expiry": "2026-11",
     "supplier": "MediCore Trading", "lot": "AMX-2025-009", "tx": [(d(6), "Dispensed", -3)]},
    {"name": "Oral Rehydration Salts", "unit": "sachets", "stock": 320, "reorder": 100, "expiry": "2028-02",
     "supplier": "HealthLine Co.", "lot": "ORS-2026-210", "tx": []},
    {"name": "Isopropyl Alcohol 70%", "unit": "bottles", "stock": 0, "reorder": 10, "expiry": "2027-09",
     "supplier": "HealthLine Co.", "lot": "ALC-2026-004", "tx": []},
]

CONSULTS = [
    {"id": 1, "pid": "2023-10482", "date": d(0), "reason": "Headache", "assessment": "Tension-type headache",
     "treatment": "Rest, hydration", "medicine": "Paracetamol 500 mg", "qty": 2, "status": "Completed",
     "temp": "36.7", "bp": "110/70", "pulse": "78", "follow": "None"},
    {"id": 2, "pid": "2022-09310", "date": d(0), "reason": "Allergic rhinitis", "assessment": "Seasonal allergy",
     "treatment": "Antihistamine", "medicine": "Cetirizine 10 mg", "qty": 1, "status": "Completed",
     "temp": "36.5", "bp": "115/75", "pulse": "72", "follow": "None"},
    {"id": 3, "pid": "2024-11205", "date": d(0), "reason": "Sprained ankle", "assessment": "Grade 1 ankle sprain",
     "treatment": "RICE, elastic bandage", "medicine": "", "qty": 0, "status": "Pending",
     "temp": "36.6", "bp": "120/80", "pulse": "80", "follow": "Recheck in 3 days"},
    {"id": 4, "pid": "2023-10482", "date": d(14), "reason": "Cough and colds", "assessment": "Upper respiratory infection",
     "treatment": "Fluids, rest", "medicine": "Paracetamol 500 mg", "qty": 4, "status": "Completed",
     "temp": "37.4", "bp": "110/70", "pulse": "84", "follow": "Return if fever persists"},
    {"id": 5, "pid": "2021-08876", "date": d(2), "reason": "Headache", "assessment": "Migraine, mild",
     "treatment": "Rest in dark room", "medicine": "Ibuprofen 200 mg", "qty": 2, "status": "Completed",
     "temp": "36.8", "bp": "118/76", "pulse": "74", "follow": "None"},
    {"id": 6, "pid": "2022-09310", "date": d(9), "reason": "Stomach ache", "assessment": "Gastritis",
     "treatment": "Diet advice", "medicine": "", "qty": 0, "status": "Completed",
     "temp": "36.6", "bp": "112/72", "pulse": "76", "follow": "None"},
]

ACCOUNTS = [
    {"name": "Admin", "email": "admin@gmail.com", "password": "admin123", "role": "Admin", "status": "Active"},
    {"name": "Maria Cruz", "email": "maria.cruz@gmail.com", "password": "nurse123", "role": "Staff", "status": "Active"},
    {"name": "Dr. Alan Reyes", "email": "alan.reyes@yahoo.com", "password": "doc12345", "role": "Guest", "status": "Active"},
]



def patient_by_id(pid):
    return next((p for p in PATIENTS if p["id"] == pid), None)


def med_status(m):
    y, mo = [int(x) for x in m["expiry"].split("-")]
    if (y, mo) < (today.year, today.month):
        return "Expired"
    if m["stock"] <= 0:
        return "Out of stock"
    if m["stock"] <= m["reorder"]:
        return "Low"
    return "In stock"


def main(page: ft.Page):
    global PATIENTS, INVENTORY, CONSULTS, ACCOUNTS
    initialize_database()
    saved_state = load_database_state()
    if saved_state:
        PATIENTS = saved_state.get("patients", PATIENTS)
        INVENTORY = saved_state.get("inventory", INVENTORY)
        CONSULTS = saved_state.get("consultations", CONSULTS)
        ACCOUNTS = saved_state.get("accounts", ACCOUNTS)
    else:
        save_database_state({
            "patients": PATIENTS, "inventory": INVENTORY,
            "consultations": CONSULTS, "accounts": ACCOUNTS,
        })
    page.title = "ClinicCare"
    state = {"screen": "signup", "params": {}, "user": None}
    sid = str(id(page))

    def persist_all():
        save_database_state({
            "patients": PATIENTS,
            "inventory": INVENTORY,
            "consultations": CONSULTS,
            "accounts": ACCOUNTS,
        })

    def can(action):
        role = (state["user"] or {}).get("role", "Guest")
        return action in PERMS.get(role, set())
    page.padding = 0
    page.spacing = 0
    page.bgcolor = CREAM
    # Desktop: start phone-sized but freely resizable. Phones/tablets: fills the screen.
    try:
        page.window.width = 420
        page.window.height = 850
        page.window.min_width = 320
        page.window.min_height = 520
    except Exception:
        try:
            page.window_width = 420
            page.window_height = 850
            page.window_min_width = 320
            page.window_min_height = 520
        except Exception:
            pass

    MAX_APP_WIDTH = 480  # on wider screens the app is centred in a phone-style column

    def page_width():
        for getter in (lambda: page.width, lambda: page.window.width, lambda: page.window_width):
            try:
                w = getter()
                if w:
                    return w
            except Exception:
                pass
        return 400

    def dlg_width():
        return max(220, min(320, page_width() - 80))

    # ---------- dialog / toast helpers ----------
    def open_dlg(dlg):
        if hasattr(page, "show_dialog"):
            page.show_dialog(dlg)
        elif hasattr(page, "open"):
            page.open(dlg)
        else:
            if isinstance(dlg, ft.SnackBar):
                page.snack_bar = dlg
            else:
                page.dialog = dlg
            dlg.open = True
            page.update()

    def close_dlg(dlg):
        if hasattr(page, "pop_dialog"):
            page.pop_dialog()
        elif hasattr(page, "close"):
            page.close(dlg)
        else:
            dlg.open = False
            page.update()

    def toast(msg):
        open_dlg(ft.SnackBar(ft.Text(msg)))

    def go(screen, **params):
        state["screen"] = screen
        state["params"] = params
        render()

    # ---------- reusable widgets ----------
    def btn(label, on_click, kind="gold", icon=None, expand=False):
        bg, fg, bd = {
            "gold": (GOLD, DARK, GOLD),
            "dark": ("#111111", WHITE, "#111111"),
            "maroon": (MAROON, GOLD, MAROON),
            "light": (WHITE, DARK, "#DDDDDD"),
            "outline": (PAPER, MAROON, GOLD),
        }[kind]
        row = []
        if icon:
            row.append(ft.Icon(icon, color=fg, size=16))
        row.append(T(label, 12, fg, True))
        return ft.Container(
            content=ft.Row(row, alignment=ft.MainAxisAlignment.CENTER, spacing=6),
            bgcolor=bg, border=border_all(1, bd), border_radius=10,
            padding=pad(12, 11, 12, 11), on_click=on_click, ink=True,
            expand=expand,
        )

    def card(*controls, on_click=None):
        return ft.Container(
            content=ft.Column(list(controls), spacing=4),
            bgcolor=PAPER, border=border_all(1, GOLD), border_radius=12,
            padding=12, on_click=on_click, ink=bool(on_click),
        )

    def stat(big, label, on_click=None):
        return ft.Container(
            content=ft.Column([T(big, 24, GOLD, True), T(label, 11, WHITE)], spacing=0),
            bgcolor=MAROON, border_radius=12, padding=pad(14, 10, 14, 10),
            on_click=on_click, ink=bool(on_click),
        )

    def stat_row(*items):
        return ft.Row([ft.Container(s, expand=1) for s in items], spacing=8)

    def section(title):
        return ft.Container(T(title, 13, MAROON, True), padding=pad(2, 6, 0, 0))

    def item(title, sub=None, trailing=None, on_click=None):
        left = [T(title, 12, DARK, True)]
        if sub:
            left.append(T(sub, 11, MUTED))
        row = [ft.Column(left, spacing=1, expand=True)]
        if trailing is not None:
            row.append(trailing)
        return ft.Container(
            content=ft.Row(row, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=pad(0, 6, 0, 6), on_click=on_click, ink=bool(on_click),
            border=ft.Border(bottom=ft.BorderSide(1, "#F0DFC0")) if hasattr(ft, "BorderSide") else None,
        )

    def badge(text):
        col = {"Completed": GREEN, "In stock": GREEN, "Active": GREEN, "Admin": MAROON, "Staff": "#1565C0", "Disabled": RED,
               "Pending": GOLD, "Low": GOLD, "Out of stock": RED, "Expired": RED}.get(text, MUTED)
        return ft.Container(T(text, 10, WHITE, True), bgcolor=col, border_radius=20,
                            padding=pad(8, 2, 8, 2))

    def field(label, value="", password=False, **kw):
        return ft.TextField(
            label=label, value=value, dense=True, text_size=13, color=DARK,
            bgcolor=WHITE, border_color=GOLD, focused_border_color=MAROON,
            border_radius=10, password=password,
            can_reveal_password=password, **kw
        )

    def dropdown(label, options, value=None):
        try:
            opts = [ft.dropdown.Option(o) for o in options]
        except AttributeError:
            opts = [ft.DropdownOption(o) for o in options]
        return ft.Dropdown(label=label, options=opts, value=value, dense=True, text_size=13,
                           color=DARK, bgcolor=WHITE, border_color=GOLD, border_radius=10)

    def chips(options, current, on_pick):
        row = []
        for o in options:
            sel = o == current
            row.append(ft.Container(
                T(o, 11, DARK if sel else MAROON, True),
                bgcolor=GOLD if sel else PAPER, border=border_all(1, GOLD),
                border_radius=20, padding=pad(12, 5, 12, 5),
                on_click=lambda e, o=o: on_pick(o), ink=True))
        return ft.Row(row, spacing=6, scroll=ft.ScrollMode.AUTO)

    def form_dialog(title, fields, on_save, save_label="Save"):
        dlg = ft.AlertDialog(modal=True, title=T(title, 15, MAROON, True))

        def do_save(e):
            if on_save() is not False:
                persist_all()
                close_dlg(dlg)
                render()

        dlg.content = ft.Column(fields, tight=True, spacing=10, width=dlg_width(), scroll=ft.ScrollMode.AUTO)
        dlg.actions = [
            ft.TextButton("Cancel", on_click=lambda e: close_dlg(dlg)),
            ft.TextButton(save_label, on_click=do_save),
        ]
        open_dlg(dlg)

    # ---------- layout ----------
    def header(title, subtitle="", back=None):
        initials = "".join(w[0] for w in (state["user"] or {"name": "Guest"})["name"].split()[:2]).upper()
        role_label = (state["user"] or {}).get("role", "Guest")
        left = []
        if back:
            left.append(ft.IconButton(ICON.ARROW_BACK, icon_color=GOLD, icon_size=20,
                                      on_click=lambda e: go(back[0], **back[1])))
        left.append(ft.Column([
            T(f'CLINICCARE · {role_label.upper()}', 8, GOLD, True),
            T(title, 20, WHITE, True),
            T(subtitle, 10, GOLD) if subtitle else ft.Container(height=0),
        ], spacing=0, expand=True))
        avatar = ft.Container(T(initials, 10, DARK, True), bgcolor=GOLD, width=30, height=30,
                              border_radius=15, alignment=ft.Alignment(0, 0),
                              on_click=lambda e: account_dialog(), ink=True)
        return ft.Container(
            ft.Row(left + [avatar], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            bgcolor=MAROON, padding=pad(14, 14, 14, 12))

    TABS = [("dashboard", "Home", ICON.HOME), ("patients", "Patients", ICON.PEOPLE),
            ("consults", "Visits", ICON.MEDICAL_SERVICES), ("inventory", "Stock", ICON.INVENTORY_2),
            ("reports", "Reports", ICON.ASSESSMENT), ("users", "Users", ICON.MANAGE_ACCOUNTS)]

    def nav(active):
        items = []
        for key, label, ic in [t for t in TABS if t[0] != "users" or can("manage_users")]:
            on = key == active
            items.append(ft.Container(
                ft.Column([ft.Icon(ic, size=20, color=GOLD if on else "#D9B8A8"),
                           T(label, 9, GOLD if on else "#D9B8A8", on)],
                          spacing=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                expand=1, on_click=lambda e, k=key: go(k), ink=True, padding=pad(0, 8, 0, 8)))
        return ft.Container(ft.Row(items, spacing=0), bgcolor=MAROON)

    def view_banner():
        if (state["user"] or {}).get("role", "Guest") != "Guest":
            return []
        return [ft.Container(
            ft.Row([ft.Icon(ICON.VISIBILITY, size=14, color=MAROON),
                    T("View-only access. You can look but not add or edit.", 11, MAROON, True, expand=True)],
                   spacing=6),
            bgcolor="#FFE2A8", border_radius=10, padding=pad(10, 8, 10, 8))]

    def account_dialog():
        u = state["user"] or {"name": "Guest", "email": "", "role": "Guest"}
        dlg = ft.AlertDialog(title=T("My account", 15, MAROON, True))
        dlg.content = ft.Column([T(u["name"], 13, DARK, True), T(u.get("email") or "Guest session", 11, MUTED),
                                 T(f'Role: {u["role"]}', 12, MAROON, True), T(PERM_TEXT[u["role"]], 11, MUTED)],
                                tight=True, spacing=6, width=dlg_width())

        def out(e):
            close_dlg(dlg)
            sign_out()
        dlg.actions = [ft.TextButton("Close", on_click=lambda e: close_dlg(dlg)),
                       ft.TextButton("Sign out", on_click=out)]
        open_dlg(dlg)

    def shell(hdr, body, active):
        return ft.Column([
            hdr,
            ft.Container(ft.Column(view_banner() + body, spacing=10, scroll=ft.ScrollMode.AUTO), expand=True,
                         padding=12, bgcolor=CREAM),
            nav(active),
        ], spacing=0, expand=True)

    # =====================================================
    # AUTH SCREENS
    # =====================================================
    def login(acc):
        state["user"] = acc
        SESSIONS[sid] = {"user": acc, "since": datetime.now().strftime("%b %d, %H:%M")}
        go("dashboard")

    def sign_out(e=None):
        SESSIONS.pop(sid, None)
        state["user"] = None
        go("signin")

    def auth_screen(signup=True):
        fw = max(240, min(page_width() - 48, 380))  # one width for every control so all line up
        email = field("Email", hint_text="name@gmail.com", keyboard_type=ft.KeyboardType.EMAIL, width=fw)
        pw = field("Password", password=True, width=fw)
        pw2 = field("Confirm password", password=True, width=fw)
        err = T("", 11, "#FFB4B4", width=fw, text_align=ft.TextAlign.CENTER)

        def submit(e):
            em, p = (email.value or "").strip().lower(), pw.value or ""
            if not em or not p:
                err.value = "Enter your email and password."
            elif not valid_email(em):
                err.value = DOMAIN_MSG
            elif signup:
                if p != pw2.value:
                    err.value = "Passwords do not match."
                elif any(a["email"] == em for a in ACCOUNTS):
                    err.value = "An account with this email already exists."
                else:
                    acc = {"name": em.split("@")[0].title(), "email": em, "password": p,
                           "role": "Guest", "status": "Active"}
                    ACCOUNTS.append(acc)
                    persist_all()
                    return login(acc)
            else:
                acc = next((a for a in ACCOUNTS if a["email"] == em and a["password"] == p), None)
                if acc and acc["status"] == "Disabled":
                    err.value = "This account is disabled."
                elif acc:
                    return login(acc)
                else:
                    err.value = "Wrong email or password."
            page.update()

        def guest(name):
            login({"name": name, "email": "", "role": "Guest", "status": "Active"})

        def full(label, cb, kind, icon=None):
            return ft.Row([btn(label, cb, kind, icon, expand=True)], width=fw)

        def ctext(text, size, color, bold=False):
            return T(text, size, color, bold, width=fw, text_align=ft.TextAlign.CENTER)

        controls = [
            ft.Container(height=24),
            ctext("ClinicCare", 28, GOLD, True),
            ctext("Create an account" if signup else "Sign in to your account", 14, WHITE, True),
            ctext("Sign up with your email and password" if signup else "Sign in with your email and password",
                  10, "#E8CFC0"),
            ft.Container(height=6), email, pw,
        ]
        if signup:
            controls.append(pw2)
        controls += [
            err,
            full("Continue" if signup else "Sign in", submit, "dark"),
            ctext("or", 10, "#E8CFC0"),
            full("Continue with Google", lambda e: guest("Google User"), "light", ICON.ACCOUNT_CIRCLE),
            full("Sign in as guest", lambda e: guest("Guest"), "light", ICON.PERSON),
            ft.Container(height=4),
            ft.Row([T("Already have an account? " if signup else "Don't have an account? ", 11, "#E8CFC0"),
                    ft.Container(T("Click here to sign in" if signup else "Create an account", 11, GOLD, True),
                                 on_click=lambda e: go("signin" if signup else "signup"))],
                   alignment=ft.MainAxisAlignment.CENTER, wrap=True, width=fw),
        ]
        return ft.Container(
            ft.Column(controls, spacing=10, scroll=ft.ScrollMode.AUTO,
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER, expand=True),
            bgcolor=MAROON, expand=True, padding=24, alignment=ft.Alignment(0, -1))

    # =====================================================
    # DASHBOARD
    # =====================================================
    def dashboard():
        todays = [c for c in CONSULTS if c["date"] == today.isoformat()]
        low = [m for m in INVENTORY if med_status(m) in ("Low", "Out of stock", "Expired")]
        recent = sorted(CONSULTS, key=lambda c: (c["date"], c["id"]), reverse=True)[:3]
        moves = []
        for m in INVENTORY:
            for t in m["tx"]:
                moves.append((t[0], m["name"], t[1], t[2], m["unit"]))
        moves.sort(reverse=True)

        body = [
            stat_row(stat(f"{len(PATIENTS):,}", "Total patients", lambda e: go("patients")),
                     stat(str(len(todays)), "Today's consultations", lambda e: go("consults"))),
            stat(str(len(low)), "Items needing attention", lambda e: go("inventory")),
            section("Stock attention"),
            card(*([item(m["name"], f'{m["stock"]} {m["unit"]} · reorder at {m["reorder"]}',
                         badge(med_status(m)), lambda e, m=m: go("medicine", name=m["name"])) for m in low]
                   or [T("All stock levels are healthy.", 11, MUTED)])),
            section("Recent consultations"),
            card(*[item(patient_by_id(c["pid"])["name"], f'{c["date"]} · {c["reason"]}', badge(c["status"]),
                        lambda e, c=c: go("consult_detail", cid=c["id"])) for c in recent]),
            section("Recent inventory movements"),
            card(*[item(f"{n} ({'+' if q > 0 else ''}{q} {u})", f"{dt} · {k}") for dt, n, k, q, u in moves[:4]]),
        ]
        return shell(header("Clinic dashboard", today.strftime("%A, %B %d, %Y")), body, "dashboard")

    # =====================================================
    # PATIENTS
    # =====================================================
    def patients():
        q = {"text": "", "prog": "All"}
        progs = ["All"] + sorted({p["program"] for p in PATIENTS})
        listcol = ft.Column(spacing=8)
        count = T("", 11, MUTED)
        chip_holder = ft.Container()

        def refresh(update=True):
            res = [p for p in PATIENTS
                   if (q["prog"] == "All" or p["program"] == q["prog"])
                   and q["text"].lower() in (p["name"] + p["id"]).lower()]
            count.value = f"{len(res)} patients"
            listcol.controls = [card(
                T(p["name"], 13, MAROON, True),
                T(f'{p["id"]} · {p["program"]}', 11, MUTED),
                T(f'{p["dept"]} · {p["contact"]}', 11, MUTED),
                on_click=lambda e, p=p: go("patient", pid=p["id"])) for p in res] or [T("No patients found.", 11, MUTED)]
            chip_holder.content = chips(progs, q["prog"], pick)
            if update:
                page.update()

        def pick(o):
            q["prog"] = o
            refresh()

        def on_search(e):
            q["text"] = e.control.value or ""
            refresh()

        def add_patient(e):
            f = {k: field(k) for k in ["Full name", "Student ID", "Program", "Department", "Age", "Contact"]}

            def save():
                if not f["Full name"].value or not f["Student ID"].value:
                    toast("Name and ID are required")
                    return False
                PATIENTS.append({
                    "id": f["Student ID"].value, "name": f["Full name"].value,
                    "program": f["Program"].value or "—", "dept": f["Department"].value or "—",
                    "age": f["Age"].value or "—", "sex": "—", "contact": f["Contact"].value or "—",
                    "blood": "—", "em_name": "—", "em_rel": "—", "em_contact": "—"})
                toast("Patient added")
            form_dialog("Add patient", list(f.values()), save)

        refresh(False)
        body = [field("Search patients", on_change=on_search, prefix_icon=ICON.SEARCH),
                chip_holder, ft.Row([count, ft.Container(expand=True)]),
                btn("Add patient", add_patient, "gold", ICON.ADD) if can("add_patient") else ft.Container(height=0),
                listcol]
        return shell(header("Patient directory", "Search and manage records"), body, "patients")

    def patient():
        p = patient_by_id(state["params"]["pid"])
        hist = sorted([c for c in CONSULTS if c["pid"] == p["id"]], key=lambda c: c["date"], reverse=True)

        def kv(k, v):
            return ft.Row([T(k, 11, MUTED, width=110), T(v, 11, DARK, True, expand=True)])

        body = [
            stat_row(stat(p["id"], "Student ID"), stat(str(len(hist)), "Consultations")),
            section("Basic details"),
            card(kv("Full name", p["name"]), kv("Program", p["program"]), kv("Department", p["dept"]),
                 kv("Age", p["age"]), kv("Sex", p["sex"]), kv("Blood type", p["blood"]), kv("Contact", p["contact"])),
            section("Emergency contact"),
            card(kv("Name", p["em_name"]), kv("Relationship", p["em_rel"]), kv("Contact", p["em_contact"])),
            section("Consultation history"),
            card(*([item(c["reason"], f'{c["date"]} · {c["assessment"]}', badge(c["status"]),
                         lambda e, c=c: go("consult_detail", cid=c["id"])) for c in hist]
                   or [T("No consultations yet.", 11, MUTED)])),
        ]

        def edit_patient(e):
            keys = [("Full name", "name"), ("Program", "program"), ("Department", "dept"), ("Age", "age"),
                    ("Sex", "sex"), ("Blood type", "blood"), ("Contact", "contact"),
                    ("Emergency contact name", "em_name"), ("Relationship", "em_rel"),
                    ("Emergency contact number", "em_contact")]
            fs = {k: field(lbl, str(p[k])) for lbl, k in keys}

            def save():
                if not (fs["name"].value or "").strip():
                    toast("Name is required")
                    return False
                for k, f in fs.items():
                    p[k] = (f.value or "").strip() or "—"
                toast("Patient updated")
            form_dialog("Edit patient", list(fs.values()), save)

        if can("consult_write"):
            body.append(btn("New consultation", lambda e: go("new_consult", pid=p["id"]), "gold", ICON.ADD))
        if can("edit_patient"):
            body.append(btn("Edit patient", edit_patient, "outline", ICON.EDIT))
        body.append(btn("Print / Export patient record (PDF)", lambda e: export_patient_pdf(p),
                        "outline", ICON.PICTURE_AS_PDF))
        return shell(header(p["name"], f'{p["id"]} · {p["program"]}', ("patients", {})), body, "patients")

    # =====================================================
    # CONSULTATIONS
    # =====================================================
    def consults():
        q = {"text": "", "f": "All"}
        listcol = ft.Column(spacing=8)
        chip_holder = ft.Container()
        title = T("", 12, MAROON, True)

        def refresh(update=True):
            res = sorted(CONSULTS, key=lambda c: (c["date"], c["id"]), reverse=True)
            if q["f"] == "Today":
                res = [c for c in res if c["date"] == today.isoformat()]
            elif q["f"] in ("Completed", "Pending"):
                res = [c for c in res if c["status"] == q["f"]]
            res = [c for c in res if q["text"].lower() in
                   (patient_by_id(c["pid"])["name"] + c["reason"]).lower()]
            title.value = f'{q["f"]} · {len(res)} records'
            listcol.controls = [card(
                ft.Row([T(patient_by_id(c["pid"])["name"], 12, MAROON, True), badge(c["status"])],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                T(f'{c["date"]} · {c["reason"]}', 11, MUTED),
                T(c["assessment"], 11, DARK),
                on_click=lambda e, c=c: go("consult_detail", cid=c["id"])) for c in res] or [T("No records.", 11, MUTED)]
            chip_holder.content = chips(["All", "Today", "Completed", "Pending"], q["f"], pick)
            if update:
                page.update()

        def pick(o):
            q["f"] = o
            refresh()

        def on_search(e):
            q["text"] = e.control.value or ""
            refresh()

        refresh(False)
        body = [field("Search records", on_change=on_search, prefix_icon=ICON.SEARCH), chip_holder,
                btn("New consultation", lambda e: go("new_consult"), "gold", ICON.ADD) if can("consult_write")
                else ft.Container(height=0), title, listcol]
        return shell(header("Consultation records", "All visits"), body, "consults")

    def new_consult():
        pre = state["params"].get("pid")
        pat = dropdown("Patient", [f'{p["name"]} ({p["id"]})' for p in PATIENTS],
                       next((f'{p["name"]} ({p["id"]})' for p in PATIENTS if p["id"] == pre), None))
        reason = field("Chief complaint")
        temp, bp, pulse = field("Temp °C"), field("BP"), field("Pulse")
        assess, treat = field("Assessment", multiline=True, min_lines=2), field("Treatment", multiline=True, min_lines=2)
        med = dropdown("Medicine dispensed (optional)", ["None"] + [m["name"] for m in INVENTORY], "None")
        qty = field("Quantity", "1", keyboard_type=ft.KeyboardType.NUMBER)
        follow = field("Follow-up instructions")
        status = dropdown("Status", ["Completed", "Pending"], "Completed")

        def save(e):
            if not pat.value or not reason.value:
                return toast("Select a patient and enter the complaint")
            pid = pat.value.split("(")[-1].rstrip(")")
            m = med.value if med.value and med.value != "None" else ""
            n = int(qty.value) if m and (qty.value or "").isdigit() else 0
            if m:
                inv = next(i for i in INVENTORY if i["name"] == m)
                if n > inv["stock"]:
                    return toast(f'Only {inv["stock"]} {inv["unit"]} in stock')
                inv["stock"] -= n
                inv["tx"].insert(0, (today.isoformat(), "Dispensed", -n))
            CONSULTS.append({
                "id": max([c["id"] for c in CONSULTS] + [0]) + 1, "pid": pid, "date": today.isoformat(), "reason": reason.value,
                "assessment": assess.value or "—", "treatment": treat.value or "—", "medicine": m, "qty": n,
                "status": status.value, "temp": temp.value or "—", "bp": bp.value or "—",
                "pulse": pulse.value or "—", "follow": follow.value or "None"})
            persist_all()
            toast("Consultation saved")
            go("consults")

        body = [section("Patient"), pat, section("Clinical intake"), reason,
                ft.Row([ft.Container(temp, expand=1), ft.Container(bp, expand=1), ft.Container(pulse, expand=1)], spacing=6),
                section("Care plan"), assess, treat, med, qty,
                section("Follow-up"), follow, status,
                ft.Row([btn("Save visit", save, "gold", expand=True),
                        btn("Cancel", lambda e: go("consults"), "outline", expand=True)], spacing=8)]
        return shell(header("New consultation", "Record a visit", ("consults", {})), body, "consults")

    def consult_detail():
        c = next(x for x in CONSULTS if x["id"] == state["params"]["cid"])
        p = patient_by_id(c["pid"])
        hist = sorted([x for x in CONSULTS if x["pid"] == p["id"]], key=lambda x: x["date"], reverse=True)

        def kv(k, v):
            return ft.Row([T(k, 11, MUTED, width=95), T(v, 11, DARK, True, expand=True)],
                          vertical_alignment=ft.CrossAxisAlignment.START)

        body = [
            section("Visit summary"),
            card(kv("Patient", f'{p["name"]} ({p["id"]})'), kv("Date", c["date"]), kv("Complaint", c["reason"]),
                 kv("Vitals", f'{c["temp"]}°C · BP {c["bp"]} · HR {c["pulse"]}'), kv("Status", c["status"])),
            section("Assessment and treatment"),
            card(kv("Assessment", c["assessment"]), kv("Treatment", c["treatment"]),
                 kv("Medicine", f'{c["medicine"]} × {c["qty"]}' if c["medicine"] else "None dispensed"),
                 kv("Follow-up", c["follow"])),
            section("Patient visit history"),
            card(*[item(x["reason"], f'{x["date"]} · {x["status"]}', None,
                        lambda e, x=x: go("consult_detail", cid=x["id"])) for x in hist]),
        ]
        if c["status"] == "Pending" and can("consult_write"):
            def complete(e):
                c["status"] = "Completed"
                persist_all()
                toast("Marked as completed")
                render()
            body.append(btn("Mark as completed", complete, "gold", ICON.CHECK))
        body.append(btn("Print / Export consultation (PDF)", lambda e: export_consult_pdf(c),
                        "outline", ICON.PICTURE_AS_PDF))
        return shell(header("Consultation detail", f'{p["name"]} · {c["date"]}', ("consults", {})), body, "consults")

    # =====================================================
    # INVENTORY
    # =====================================================
    def inventory():
        q = {"text": "", "f": "All"}
        listcol = ft.Column(spacing=8)
        chip_holder = ft.Container()

        def refresh(update=True):
            res = [m for m in INVENTORY
                   if (q["f"] == "All" or med_status(m) == q["f"]) and q["text"].lower() in m["name"].lower()]
            listcol.controls = [card(
                ft.Row([T(m["name"], 12, MAROON, True), badge(med_status(m))],
                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                T(f'{m["stock"]} {m["unit"]} · exp {m["expiry"]}', 11, MUTED),
                T(m["supplier"], 11, DARK),
                on_click=lambda e, m=m: go("medicine", name=m["name"])) for m in res] or [T("No items.", 11, MUTED)]
            chip_holder.content = chips(["All", "In stock", "Low", "Expired"], q["f"], pick)
            if update:
                page.update()

        def pick(o):
            q["f"] = o
            refresh()

        def on_search(e):
            q["text"] = e.control.value or ""
            refresh()

        def add_item(e):
            f = {k: field(k) for k in ["Name", "Unit (tabs, caps...)", "Stock", "Reorder level",
                                        "Expiry (YYYY-MM)", "Supplier"]}

            def save():
                v = {k: (x.value or "").strip() for k, x in f.items()}
                if not v["Name"] or not v["Stock"].isdigit() or not valid_expiry(v["Expiry (YYYY-MM)"]):
                    toast("Check name, stock and expiry (YYYY-MM)")
                    return False
                INVENTORY.append({"name": v["Name"], "unit": v["Unit (tabs, caps...)"] or "units",
                                  "stock": int(v["Stock"]),
                                  "reorder": int(v["Reorder level"]) if v["Reorder level"].isdigit() else 0,
                                  "expiry": v["Expiry (YYYY-MM)"], "supplier": v["Supplier"] or "—", "lot": "—",
                                  "tx": [(today.isoformat(), "Restocked", int(v["Stock"]))]})
                toast("Item added")
            form_dialog("Add item", list(f.values()), save)

        refresh(False)
        total = sum(m["stock"] for m in INVENTORY)
        low = len([m for m in INVENTORY if med_status(m) in ("Low", "Out of stock")])
        exp = len([m for m in INVENTORY if med_status(m) == "Expired"])
        body = [field("Search records", on_change=on_search, prefix_icon=ICON.SEARCH), chip_holder,
                stat(f"{total:,}", "Total units"),
                stat_row(stat(str(low), "Low / out"), stat(str(exp), "Expired")),
                btn("Add item", add_item, "gold", ICON.ADD) if can("edit_inventory") else ft.Container(height=0),
                section("Medicines and supplies"), listcol]
        return shell(header("Medical inventory", "Medicines and supplies"), body, "inventory")

    def medicine():
        m = next(i for i in INVENTORY if i["name"] == state["params"]["name"])

        def kv(k, v):
            return ft.Row([T(k, 11, MUTED, width=100), T(v, 11, DARK, True, expand=True)])

        def restock(e):
            qf = field("Quantity to add", keyboard_type=ft.KeyboardType.NUMBER)

            def save():
                if not (qf.value or "").isdigit() or int(qf.value) <= 0:
                    toast("Enter a valid quantity")
                    return False
                m["stock"] += int(qf.value)
                m["tx"].insert(0, (today.isoformat(), "Restocked", int(qf.value)))
            form_dialog("Restock", [qf], save)

        body = [
            stat(f'{m["stock"]} {m["unit"]}', "In stock"),
            stat_row(stat(str(m["reorder"]), "Reorder level"), stat(m["expiry"], "Expiry")),
            section("Status and supplier"),
            card(kv("Status", med_status(m)), kv("Supplier", m["supplier"]), kv("Lot number", m["lot"])),
            section("Transaction history"),
            card(*([item(f'{k} ({"+" if q > 0 else ""}{q})', dt) for dt, k, q in m["tx"]]
                   or [T("No transactions.", 11, MUTED)])),
        ]

        def edit_item(e):
            f = {"unit": field("Unit", m["unit"]),
                 "stock": field("Stock count", str(m["stock"]), keyboard_type=ft.KeyboardType.NUMBER),
                 "reorder": field("Reorder level", str(m["reorder"]), keyboard_type=ft.KeyboardType.NUMBER),
                 "expiry": field("Expiry (YYYY-MM)", m["expiry"]),
                 "supplier": field("Supplier", m["supplier"]),
                 "lot": field("Lot number", m["lot"])}

            def save():
                v = {k: (x.value or "").strip() for k, x in f.items()}
                if not v["stock"].isdigit() or not v["reorder"].isdigit() or not valid_expiry(v["expiry"]):
                    toast("Check stock, reorder level and expiry (YYYY-MM)")
                    return False
                diff = int(v["stock"]) - m["stock"]
                if diff:
                    m["tx"].insert(0, (today.isoformat(), "Adjusted", diff))
                m.update({"unit": v["unit"] or m["unit"], "stock": int(v["stock"]), "reorder": int(v["reorder"]),
                          "expiry": v["expiry"], "supplier": v["supplier"] or "—", "lot": v["lot"] or "—"})
                toast("Item updated")
            form_dialog("Edit item", list(f.values()), save)

        if can("edit_inventory"):
            body.append(btn("Restock", restock, "gold", ICON.ADD))
            body.append(btn("Edit item", edit_item, "outline", ICON.EDIT))
        return shell(header(m["name"], "Medicine detail", ("inventory", {})), body, "inventory")

    # ---------- document generation / printing ----------
    def open_document(path):
        path = str(path)
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
            toast(f"Opened: {Path(path).name}")
        except Exception as ex:
            toast(f"Could not open document: {ex}")

    def export_record_pdf(title, rows, folder, filename_prefix):
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.units import mm
        except ImportError:
            toast("PDF support is missing. Install reportlab from requirements.txt.")
            return
        out = documents_dir() / folder / f"{filename_prefix}-{datetime.now():%Y%m%d-%H%M%S}.pdf"
        styles = getSampleStyleSheet()
        story = [Paragraph("ClinicCare", styles["Title"]),
                 Paragraph(title, styles["Heading2"]),
                 Paragraph(f"Generated: {datetime.now():%B %d, %Y %H:%M}", styles["Normal"]),
                 Spacer(1, 10)]
        data = [[str(k), str(v)] for k, v in rows]
        table = Table(data, colWidths=[42*mm, 125*mm])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#FFF4E0")),
            ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#6B0F14")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D8C6A5")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(table)
        SimpleDocTemplate(str(out), pagesize=A4).build(story)
        open_document(out)

    def export_patient_pdf(p):
        rows = [
            ("Student ID", p.get("id", "")), ("Full name", p.get("name", "")),
            ("Program", p.get("program", "")), ("Department", p.get("dept", "")),
            ("Age", p.get("age", "")), ("Sex", p.get("sex", "")),
            ("Blood type", p.get("blood", "")), ("Contact", p.get("contact", "")),
            ("Emergency contact", p.get("em_name", "")),
            ("Relationship", p.get("em_rel", "")), ("Emergency number", p.get("em_contact", "")),
        ]
        export_record_pdf("Patient Record", rows, "patients", f"patient-{p.get('id', 'record')}")

    def export_consult_pdf(c):
        p = patient_by_id(c["pid"]) or {}
        rows = [
            ("Consultation ID", c.get("id", "")), ("Patient", p.get("name", "Unknown")),
            ("Student ID", c.get("pid", "")), ("Date", c.get("date", "")),
            ("Chief complaint", c.get("reason", "")), ("Assessment", c.get("assessment", "")),
            ("Treatment", c.get("treatment", "")), ("Medicine", c.get("medicine") or "None"),
            ("Quantity", c.get("qty", 0)), ("Status", c.get("status", "")),
            ("Temperature", c.get("temp", "")), ("Blood pressure", c.get("bp", "")),
            ("Pulse", c.get("pulse", "")), ("Follow-up", c.get("follow", "")),
        ]
        export_record_pdf("Consultation Record", rows, "consultations", f"consultation-{c.get('id', 'record')}")

    def create_backup(e=None):
        target = backup_database()
        toast(f"Backup created: {target}")

    def export_report_csv(e=None):
        out = documents_dir() / "reports" / f"cliniccare-report-{datetime.now():%Y%m%d-%H%M%S}.csv"
        with out.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Consultation ID", "Date", "Patient ID", "Patient", "Reason",
                             "Assessment", "Treatment", "Medicine", "Quantity", "Status",
                             "Temperature", "Blood Pressure", "Pulse", "Follow-up"])
            for c in CONSULTS:
                p = patient_by_id(c["pid"]) or {}
                writer.writerow([c["id"], c["date"], c["pid"], p.get("name", ""),
                                 c["reason"], c["assessment"], c["treatment"], c["medicine"],
                                 c["qty"], c["status"], c["temp"], c["bp"], c["pulse"], c["follow"]])
        open_document(out)

    def export_report_pdf(e=None):
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.units import mm
        except ImportError:
            toast("PDF support is missing. Install reportlab from requirements.txt.")
            return
        out = documents_dir() / "reports" / f"cliniccare-report-{datetime.now():%Y%m%d-%H%M%S}.pdf"
        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(str(out), pagesize=landscape(A4),
                                rightMargin=12*mm, leftMargin=12*mm,
                                topMargin=12*mm, bottomMargin=12*mm)
        story = [Paragraph("ClinicCare — Consultation Report", styles["Title"]),
                 Paragraph(f"Generated: {datetime.now():%B %d, %Y %H:%M}", styles["Normal"]),
                 Spacer(1, 8)]
        data = [["ID", "Date", "Patient", "Complaint", "Assessment", "Medicine", "Qty", "Status"]]
        for c in CONSULTS:
            p = patient_by_id(c["pid"]) or {}
            clean = lambda value: str(value or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            data.append([str(c["id"]), clean(c["date"]), clean(p.get("name", "Unknown")),
                         clean(c["reason"]), clean(c["assessment"]), clean(c["medicine"] or "—"),
                         str(c["qty"]), clean(c["status"])])
        table = Table(data, repeatRows=1, colWidths=[12*mm, 22*mm, 34*mm, 35*mm, 48*mm, 38*mm, 12*mm, 22*mm])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6B0F14")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8C6A5")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FFF4E0")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(table)
        doc.build(story)
        open_document(out)

    def reports():
        reasons = {}
        for c in CONSULTS:
            reasons[c["reason"]] = reasons.get(c["reason"], 0) + 1
        top = sorted(reasons.items(), key=lambda x: -x[1])
        mx = max([n for _, n in top] or [1])
        dispensed = sum(c["qty"] for c in CONSULTS)

        # last 7 days trend
        days = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
        trend = []
        for dd in days:
            n = len([c for c in CONSULTS if c["date"] == dd.isoformat()])
            trend.append(ft.Row([T(dd.strftime("%a %d"), 11, MUTED, width=60),
                                 ft.Container(width=max(n * 30, 3), height=10, bgcolor=MAROON, border_radius=5),
                                 T(n, 11, DARK, True)]))
        bars = [ft.Row([T(r, 11, DARK, width=110),
                        ft.Container(width=n / mx * 120, height=10, bgcolor=GOLD, border_radius=5),
                        T(n, 11, DARK, True)]) for r, n in top]

        body = [
            ft.Row([btn("Export PDF / Print", export_report_pdf, "outline", ICON.PICTURE_AS_PDF, True),
                    btn("Export CSV", export_report_csv, "outline", ICON.TABLE_CHART, True)],
                   spacing=8),
            btn("Back up local database", create_backup, "outline", ICON.SAVE),
            T(f"Local database: {database_path()}", 9, MUTED),
            stat(str(len(CONSULTS)), "Consultations"),
            stat_row(stat(str(dispensed), "Items dispensed"),
                     stat(f'{len([c for c in CONSULTS if c["status"] == "Pending"])}', "Pending")),
            section("Consultation trends (7 days)"), card(*trend),
            section("Frequent reasons"), card(*bars),
        ]
        return shell(header("Reports", "Clinic activity summary"), body, "reports")

    # =====================================================
    # USERS
    # =====================================================
    def users():
        def create(e):
            f = {"Full name": field("Full name"), "Email": field("Email (@gmail.com / @yahoo.com)"),
                 "Password": field("Password", password=True)}
            role = dropdown("Role", ROLES, "Guest")

            def save():
                em = (f["Email"].value or "").strip().lower()
                if not f["Full name"].value or not em or not f["Password"].value:
                    toast("Fill in all fields")
                    return False
                if not valid_email(em):
                    toast(DOMAIN_MSG)
                    return False
                if any(a["email"] == em for a in ACCOUNTS):
                    toast("Email already used")
                    return False
                ACCOUNTS.append({"name": f["Full name"].value, "email": em, "password": f["Password"].value,
                                 "role": role.value, "status": "Active"})
                toast("Account created")
            form_dialog("Create account", list(f.values()) + [role], save)

        def manage(a):
            role = dropdown("Role", ROLES, a["role"])
            status = dropdown("Status", ["Active", "Disabled"], a["status"])

            def save():
                other_admins = [x for x in ACCOUNTS if x is not a and x["role"] == "Admin" and x["status"] == "Active"]
                if not other_admins and (role.value != "Admin" or status.value != "Active"):
                    toast("At least one active admin is required")
                    return False
                a["role"], a["status"] = role.value, status.value
                toast("Account updated")
            form_dialog(f'Manage {a["name"]}', [T(a["email"], 11, MUTED), role, status], save)

        sess = list(SESSIONS.values())
        mine = SESSIONS.get(sid)
        body = [
            btn("Create account", create, "gold", ICON.ADD),
            stat_row(stat(str(len(ACCOUNTS)), "User accounts"), stat(str(len(sess)), "Signed in now")),
            section("Signed-in accounts"),
            card(*([item(s_["user"]["name"] + (" (you)" if s_ is mine else ""),
                         f'{s_["user"]["email"] or "Guest session"} · since {s_["since"]}',
                         badge(s_["user"]["role"])) for s_ in sess] or [T("No active sessions.", 11, MUTED)])),
            section("User accounts and roles"),
            card(*[item(a["name"], f'{a["email"]} · {a["status"]}', badge(a["role"]),
                        lambda e, a=a: manage(a)) for a in ACCOUNTS]),
            T("Tap an account to change its role or enable/disable it.", 10, MUTED),
            section("Role permissions"),
            card(*[item(r, PERM_TEXT[r]) for r in ROLES]),
            btn("Sign out", sign_out, "maroon", ICON.LOGOUT),
        ]
        return shell(header("Users and accounts", "Roles and access"), body, "users")

    # ---------- router ----------
    SCREENS = {
        "signup": lambda: auth_screen(True), "signin": lambda: auth_screen(False),
        "dashboard": dashboard, "patients": patients, "patient": patient,
        "consults": consults, "new_consult": new_consult, "consult_detail": consult_detail,
        "inventory": inventory, "medicine": medicine, "reports": reports, "users": users,
    }

    def render():
        u = state["user"]
        if u and u.get("status") == "Disabled":  # an admin disabled this account
            SESSIONS.pop(sid, None)
            state["user"] = None
            state["screen"] = "signin"
        scr = state["screen"]
        if scr not in ("signup", "signin") and not state["user"]:
            state["screen"] = "signin"
        elif scr == "users" and not can("manage_users"):
            state["screen"] = "dashboard"
        elif scr == "new_consult" and not can("consult_write"):
            state["screen"] = "dashboard"
        page.clean()
        screen = SCREENS[state["screen"]]()
        state["wide"] = page_width() > MAX_APP_WIDTH + 40
        if state["wide"]:
            screen = ft.Container(
                ft.Row([ft.Container(screen, width=MAX_APP_WIDTH)],
                       alignment=ft.MainAxisAlignment.CENTER,
                       vertical_alignment=ft.CrossAxisAlignment.STRETCH, expand=True),
                bgcolor="#2B0508", expand=True)
        page.add(screen)
        page.update()

    def on_resize(e=None):
        # only rebuild when we cross between phone layout and wide layout
        if (page_width() > MAX_APP_WIDTH + 40) != state.get("wide"):
            render()

    for attr in ("on_resize", "on_resized"):
        try:
            setattr(page, attr, on_resize)
        except Exception:
            pass

    try:
        page.on_disconnect = lambda e: SESSIONS.pop(sid, None)
    except Exception:
        pass

    render()


if __name__ == "__main__":
    try:
        ft.run(main)
    except AttributeError:
        ft.app(target=main)