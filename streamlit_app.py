import io
import sqlite3
from contextlib import closing
from datetime import date, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Loan Recovery Management", page_icon="🏦", layout="wide")

DB = "recovery_management.db"
NOTICE_DAYS = 35

# Menu label -> (action name, status options)
ACTIONS = {
    "35 days notice": ("35 Days Notice", ["Draft", "Published", "Expired", "Settled"]),
    "Blacklisting": ("Blacklisting", ["Pending", "Submitted", "Blacklisted", "Rejected", "Released"]),
    "DCGF claim": ("DCGF Claim", ["Pending", "Submitted", "Approved", "Received", "Rejected"]),
    "Write-off": ("Write-off", ["Pending", "Recommended", "Approved", "Completed", "Rejected"]),
}

LABELS = {
    "member_id": "Member ID", "borrower_name": "Borrower", "account_no": "Account no.",
    "province": "Province", "area": "Area office", "branch": "Branch",
    "outstanding": "Outstanding (Rs.)", "overdue": "Overdue (Rs.)", "phone": "Contact",
    "action": "Action", "action_date": "Date", "status": "Status",
    "amount": "Amount (Rs.)", "reference": "Reference", "remarks": "Remarks",
}

st.markdown("""
<style>
[data-testid="stSidebar"] {background:#0f2a43;}
[data-testid="stSidebar"] * {color:#eef3f8;}
[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.3);
    border-top:3px solid #b3202a; border-radius:6px; padding:12px 16px;}
h1 {font-size:1.8rem;}
</style>
""", unsafe_allow_html=True)


# ---------- Database ----------
def run(sql, params=()):
    with closing(sqlite3.connect(DB)) as con, con:
        con.execute(sql, params)


def query(sql, params=()):
    with closing(sqlite3.connect(DB)) as con:
        return pd.read_sql_query(sql, con, params=params)


run("""CREATE TABLE IF NOT EXISTS borrowers (
    id INTEGER PRIMARY KEY AUTOINCREMENT, member_id TEXT UNIQUE, borrower_name TEXT,
    account_no TEXT UNIQUE, province TEXT, area TEXT, branch TEXT,
    outstanding REAL, overdue REAL, phone TEXT)""")
run("""CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, account_no TEXT, action TEXT,
    action_date TEXT, status TEXT, amount REAL, reference TEXT, remarks TEXT)""")


# ---------- Helpers ----------
def show(df):
    if df.empty:
        st.info("No records yet.")
    else:
        st.dataframe(df.drop(columns="id", errors="ignore").rename(columns=LABELS),
                     hide_index=True, width="stretch")


def flash(message):
    st.session_state["flash"] = message
    st.rerun()


def pick_account(df):
    names = dict(zip(df["account_no"], df["borrower_name"]))
    return st.selectbox("Loan account (type to search)", list(names),
                        format_func=lambda a: f"{a}  |  {names[a]}")


def history_of(account):
    return query("SELECT * FROM history WHERE account_no=? ORDER BY action_date DESC, id DESC",
                 (account,))


def notice_deadlines(history, borrowers):
    """Accounts whose latest 35 days notice is still 'Published'."""
    notices = history[history["action"] == "35 Days Notice"]
    latest = notices.sort_values("id").groupby("account_no").tail(1)
    open_ = latest[latest["status"] == "Published"].merge(
        borrowers[["account_no", "borrower_name", "branch"]], on="account_no")
    if open_.empty:
        return open_
    deadline = pd.to_datetime(open_["action_date"]) + timedelta(days=NOTICE_DAYS)
    open_["Deadline"] = deadline.dt.date
    open_["Days left"] = (deadline - pd.Timestamp(date.today())).dt.days
    cols = ["account_no", "borrower_name", "branch", "action_date", "Deadline", "Days left"]
    return open_[cols].sort_values("Days left")


def to_excel(sheets):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, df in sheets.items():
            df.drop(columns="id").rename(columns=LABELS).to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            for column in ws.columns:
                ws.column_dimensions[column[0].column_letter].width = 20
                for cell in column:
                    if cell.data_type == "f":  # keep typed text from running as a formula
                        cell.data_type = "s"
    return buffer.getvalue()


# ---------- Sidebar ----------
st.sidebar.markdown("## 🏦 NMB Recovery Portal")
st.sidebar.caption("Loan recovery and legal action tracking")
menu = st.sidebar.radio("Menu", ["Dashboard", "Register borrower", "Account profile",
                                 *ACTIONS, "Recovery history", "Reports"])

borrowers = query("SELECT * FROM borrowers ORDER BY borrower_name")
history = query("SELECT * FROM history ORDER BY id DESC")

st.title({"Dashboard": "Recovery dashboard", "Reports": "Reports and export"}.get(menu, menu))
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

if borrowers.empty and menu not in ("Dashboard", "Register borrower", "Reports"):
    st.info("Register a borrower first.")
    st.stop()

# ---------- Pages ----------
if menu == "Dashboard":
    c1, c2, c3 = st.columns(3)
    c1.metric("Borrowers", len(borrowers))
    c2.metric("Total outstanding", f"Rs. {borrowers['outstanding'].sum():,.0f}")
    c3.metric("Total overdue", f"Rs. {borrowers['overdue'].sum():,.0f}")

    # Count accounts, not rows, so repeated updates are not counted twice
    for col, (action, _) in zip(st.columns(4), ACTIONS.values()):
        col.metric(f"{action} (accounts)",
                   history.loc[history["action"] == action, "account_no"].nunique())

    st.subheader("35 days notice deadlines")
    deadlines = notice_deadlines(history, borrowers)
    if not deadlines.empty:
        overdue_count = int((deadlines["Days left"] < 0).sum())
        if overdue_count:
            st.error(f"{overdue_count} notice(s) past the {NOTICE_DAYS} day deadline.")
    show(deadlines)

    st.subheader("Current status by action")
    if not history.empty:
        latest = history.sort_values("id").groupby(["account_no", "action"]).tail(1)
        st.dataframe(pd.crosstab(latest["action"], latest["status"]), width="stretch")
    else:
        st.info("No recovery actions recorded yet.")

elif menu == "Register borrower":
    with st.form("borrower_form"):
        c1, c2 = st.columns(2)
        data = {
            "member_id": c1.text_input("Member ID *"),
            "borrower_name": c2.text_input("Borrower name *"),
            "account_no": c1.text_input("Loan account number *"),
            "phone": c2.text_input("Contact number"),
            "province": c1.selectbox("Province", ["Koshi", "Madhesh", "Bagmati", "Gandaki",
                                                  "Lumbini", "Karnali", "Sudurpashchim"]),
            "area": c2.text_input("Area office"),
            "branch": c1.text_input("Branch"),
            "outstanding": c2.number_input("Outstanding amount (Rs.)", min_value=0.0),
            "overdue": c1.number_input("Overdue amount (Rs.)", min_value=0.0),
        }
        if st.form_submit_button("Save borrower", type="primary"):
            data = {k: v.strip() if isinstance(v, str) else v for k, v in data.items()}
            if not (data["member_id"] and data["borrower_name"] and data["account_no"]):
                st.error("Fill in Member ID, Borrower name and Loan account number.")
            else:
                try:
                    run(f"INSERT INTO borrowers ({','.join(data)}) "
                        f"VALUES ({','.join('?' * len(data))})", tuple(data.values()))
                    flash("Borrower saved.")
                except sqlite3.IntegrityError:
                    st.error("This Member ID or account number is already registered.")

elif menu == "Account profile":
    account = pick_account(borrowers)
    r = borrowers[borrowers["account_no"] == account].iloc[0]
    st.subheader(r["borrower_name"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Member ID", r["member_id"])
    c2.metric("Outstanding", f"Rs. {r['outstanding']:,.0f}")
    c3.metric("Overdue", f"Rs. {r['overdue']:,.0f}")
    st.caption(f"Branch: {r['branch']}, Area office: {r['area']}, "
               f"Province: {r['province']}, Contact: {r['phone']}")

    with st.expander("Update amounts and contact"):
        with st.form(f"edit_{account}"):
            outstanding = st.number_input("Outstanding (Rs.)", min_value=0.0, value=float(r["outstanding"]))
            overdue = st.number_input("Overdue (Rs.)", min_value=0.0, value=float(r["overdue"]))
            phone = st.text_input("Contact number", value=r["phone"] or "")
            if st.form_submit_button("Save changes", type="primary"):
                run("UPDATE borrowers SET outstanding=?, overdue=?, phone=? WHERE account_no=?",
                    (outstanding, overdue, phone.strip(), account))
                flash("Changes saved.")

    st.subheader("Recovery history")
    show(history_of(account))

elif menu in ACTIONS:
    action, statuses = ACTIONS[menu]
    # Outside the form so borrower details refresh when the account changes
    account = pick_account(borrowers)
    r = borrowers[borrowers["account_no"] == account].iloc[0]
    st.info(f"{r['borrower_name']}, {r['branch']} branch. Outstanding Rs. {r['outstanding']:,.0f}")

    with st.form("action_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        action_date = c1.date_input("Action date", date.today())
        status = c2.selectbox("Status", statuses)
        amount = c1.number_input("Amount (Rs.)", min_value=0.0)
        reference = c2.text_input("Reference, letter or voucher number")
        remarks = st.text_area("Remarks")
        if st.form_submit_button("Save record", type="primary"):
            run("""INSERT INTO history (account_no, action, action_date, status,
                   amount, reference, remarks) VALUES (?,?,?,?,?,?,?)""",
                (account, action, str(action_date), status, amount, reference.strip(), remarks.strip()))
            flash("Record saved.")

    st.subheader("Previous records for this account")
    past = history_of(account)
    show(past[past["action"] == action])

elif menu == "Recovery history":
    show(history_of(pick_account(borrowers)))

else:
    chosen = st.multiselect("Branch (leave empty for all)",
                            sorted(borrowers["branch"].dropna().unique()))
    b = borrowers[borrowers["branch"].isin(chosen)] if chosen else borrowers
    h = history[history["account_no"].isin(b["account_no"])]
    st.subheader("Borrowers")
    show(b)
    st.subheader("Recovery actions")
    show(h)
    st.download_button("Download Excel report", to_excel({"Borrowers": b, "History": h}),
                       file_name=f"recovery_report_{date.today()}.xlsx", type="primary")
