
import streamlit as st
import sqlite3
import pandas as pd
from datetime import date
import json

st.set_page_config(
    page_title="Loan Recovery Management",
    page_icon="🏦",
    layout="wide"
)

DB = "recovery_management.db"

# ---------------- DATABASE ----------------

def connect():
    return sqlite3.connect(DB, check_same_thread=False)

def initialize():
    con = connect()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS borrowers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id TEXT UNIQUE,
            borrower_name TEXT,
            account_no TEXT UNIQUE,
            province TEXT,
            area TEXT,
            branch TEXT,
            outstanding REAL,
            overdue REAL,
            phone TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_no TEXT,
            action TEXT,
            action_date TEXT,
            status TEXT,
            amount REAL,
            reference TEXT,
            remarks TEXT
        )
    """)

    con.commit()
    con.close()

initialize()

def get_borrowers():
    con = connect()
    df = pd.read_sql_query("SELECT * FROM borrowers", con)
    con.close()
    return df

def get_history(account):
    con = connect()
    df = pd.read_sql_query(
        "SELECT * FROM history WHERE account_no=? ORDER BY id DESC",
        con, params=(account,)
    )
    con.close()
    return df

# ---------------- SIDEBAR ----------------

st.sidebar.markdown("## 🏦 NMB Recovery Portal")
st.sidebar.caption("Loan Recovery & Legal Action Tracking")

menu = st.sidebar.radio(
    "MAIN MENU",
    [
        "📊 Dashboard",
        "👤 Borrower Registration",
        "📁 Loan Account Profile",
        "📢 35 Days Notice",
        "🚫 Blacklisting",
        "🛡️ DCGF Claim",
        "📝 Write-off",
        "📜 Recovery History",
        "📥 Reports & Export"
    ]
)

borrowers = get_borrowers()

# ---------------- DASHBOARD ----------------

if menu == "📊 Dashboard":

    st.title("Recovery Management Dashboard")
    st.caption("Complete Loan Recovery & Legal Action Monitoring")

    con = connect()
    total = pd.read_sql_query(
        "SELECT COUNT(*) AS n FROM borrowers", con
    ).iloc[0]["n"]

    actions = pd.read_sql_query(
        "SELECT action, status, amount FROM history", con
    )
    con.close()

    def count_action(action):
        return len(actions[actions["action"] == action])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Borrowers", total)
    c2.metric("35 Days Notice", count_action("35 Days Notice"))
    c3.metric("Blacklisting", count_action("Blacklisting"))
    c4.metric("DCGF Claims", count_action("DCGF Claim"))

    c5, c6 = st.columns(2)
    c5.metric("Write-off Records", count_action("Write-off"))
    c6.metric(
        "Total Outstanding",
        f"Rs. {borrowers['outstanding'].sum():,.0f}"
        if not borrowers.empty else "Rs. 0"
    )

    st.subheader("Action Status Summary")
    if not actions.empty:
        st.bar_chart(actions.groupby("action").size())
        st.dataframe(actions, use_container_width=True)
    else:
        st.info("No recovery action records available.")

# ---------------- BORROWER REGISTRATION ----------------

elif menu == "👤 Borrower Registration":

    st.title("Borrower Registration")

    with st.form("borrower_form"):

        c1, c2 = st.columns(2)

        member_id = c1.text_input("Member ID *")
        borrower_name = c2.text_input("Borrower Name *")

        account_no = c1.text_input("Loan Account Number *")
        phone = c2.text_input("Contact Number")

        province = c1.text_input("Province")
        area = c2.text_input("Area Office")

        branch = c1.text_input("Branch")
        outstanding = c2.number_input(
            "Outstanding Amount", min_value=0.0
        )

        overdue = c1.number_input(
            "Overdue Amount", min_value=0.0
        )

        save = st.form_submit_button("Save Borrower")

        if save:
            if not member_id or not borrower_name or not account_no:
                st.error("Please fill all mandatory fields.")
            else:
                try:
                    con = connect()
                    con.execute("""
                        INSERT INTO borrowers
                        (member_id, borrower_name, account_no,
                         province, area, branch, outstanding,
                         overdue, phone)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        member_id, borrower_name, account_no,
                        province, area, branch, outstanding,
                        overdue, phone
                    ))
                    con.commit()
                    con.close()
                    st.success("Borrower registered successfully.")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Member ID or Account Number already exists.")

# ---------------- ACCOUNT PROFILE ----------------

elif menu == "📁 Loan Account Profile":

    st.title("Loan Account Profile")

    if borrowers.empty:
        st.info("Register a borrower first.")
    else:
        account = st.selectbox(
            "Select Loan Account",
            borrowers["account_no"].tolist()
        )

        record = borrowers[
            borrowers["account_no"] == account
        ].iloc[0]

        st.subheader(record["borrower_name"])

        c1, c2, c3 = st.columns(3)
        c1.metric("Member ID", record["member_id"])
        c2.metric("Outstanding", f"Rs. {record['outstanding']:,.0f}")
        c3.metric("Overdue", f"Rs. {record['overdue']:,.0f}")

        st.write("**Branch:**", record["branch"])
        st.write("**Area Office:**", record["area"])
        st.write("**Province:**", record["province"])
        st.write("**Account Number:**", record["account_no"])

        st.subheader("Complete Recovery History")
        st.dataframe(get_history(account), use_container_width=True)

# ---------------- ACTION TRACKING ----------------

elif menu in [
    "📢 35 Days Notice",
    "🚫 Blacklisting",
    "🛡️ DCGF Claim",
    "📝 Write-off"
]:

    action_map = {
        "📢 35 Days Notice": "35 Days Notice",
        "🚫 Blacklisting": "Blacklisting",
        "🛡️ DCGF Claim": "DCGF Claim",
        "📝 Write-off": "Write-off"
    }

    action = action_map[menu]
    st.title(action + " Tracking")

    if borrowers.empty:
        st.warning("Please register a borrower first.")
    else:
        with st.form("action_form"):

            account = st.selectbox(
                "Loan Account Number",
                borrowers["account_no"].tolist()
            )

            selected = borrowers[
                borrowers["account_no"] == account
            ].iloc[0]

            st.info(
                f"Borrower: {selected['borrower_name']} | "
                f"Branch: {selected['branch']}"
            )

            action_date = st.date_input("Action Date", date.today())

            if action == "35 Days Notice":
                st.caption("Record notice publication and expiry details.")
                status = st.selectbox(
                    "Notice Status",
                    ["Draft", "Published", "Expired", "Settled"]
                )
            elif action == "Blacklisting":
                status = st.selectbox(
                    "Blacklisting Status",
                    ["Pending", "Submitted", "Blacklisted",
                     "Rejected", "Released"]
                )
            elif action == "DCGF Claim":
                status = st.selectbox(
                    "DCGF Claim Status",
                    ["Pending", "Submitted", "Approved",
                     "Received", "Rejected"]
                )
            else:
                status = st.selectbox(
                    "Write-off Status",
                    ["Pending", "Recommended", "Approved",
                     "Completed", "Rejected"]
                )

            amount = st.number_input(
                "Amount (NPR)", min_value=0.0
            )

            reference = st.text_input(
                "Reference / Letter / Voucher Number"
            )

            remarks = st.text_area("Remarks")

            save_action = st.form_submit_button("Save Record")

            if save_action:
                con = connect()
                con.execute("""
                    INSERT INTO history
                    (account_no, action, action_date,
                     status, amount, reference, remarks)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    account, action, str(action_date),
                    status, amount, reference, remarks
                ))
                con.commit()
                con.close()

                st.success("Record saved successfully.")
                st.rerun()

# ---------------- RECOVERY HISTORY ----------------

elif menu == "📜 Recovery History":

    st.title("Complete Recovery History")

    if borrowers.empty:
        st.info("No borrower records available.")
    else:
        account = st.selectbox(
            "Search Loan Account",
            borrowers["account_no"].tolist()
        )

        st.dataframe(
            get_history(account),
            use_container_width=True
        )

# ---------------- REPORTS ----------------

elif menu == "📥 Reports & Export":

    st.title("Reports & Data Export")

    borrowers = get_borrowers()

    con = connect()
    history = pd.read_sql_query(
        "SELECT * FROM history", con
    )
    con.close()

    st.subheader("Borrower Records")
    st.dataframe(borrowers, use_container_width=True)

    st.download_button(
        "Download Borrower Excel",
        data=borrowers.to_csv(index=False).encode("utf-8-sig"),
        file_name="borrower_records.csv",
        mime="text/csv"
    )

    st.subheader("Recovery Action Records")
    st.dataframe(history, use_container_width=True)

    st.download_button(
        "Download Recovery History",
        data=history.to_csv(index=False).encode("utf-8-sig"),
        file_name="recovery_history.csv",
        mime="text/csv"
    )
