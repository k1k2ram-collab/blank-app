
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="Recovery Management System",
    page_icon="📊",
    layout="wide"
)

st.title("📊 NMB Recovery Management Portal")
st.caption("Loan Recovery Monitoring System")

st.sidebar.title("Navigation")

menu = st.sidebar.radio(
    "Select Module",
    [
        "Dashboard",
        "Overdue Portfolio",
        "Recovery Tracking",
        "Branch Performance",
        "Reports"
    ]
)

# Demo Data
data = {
    "Branch": ["Pokhara", "Kathmandu", "Chitwan", "Birgunj", "Butwal"],
    "Borrowers": [120, 150, 100, 130, 110],
    "Loan Outstanding": [5000000, 7000000, 4500000, 6000000, 5500000],
    "Overdue Amount": [500000, 800000, 300000, 900000, 400000],
    "Recovery": [300000, 450000, 200000, 500000, 350000]
}

df = pd.DataFrame(data)

if menu == "Dashboard":

    st.header("Management Dashboard")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Branches", len(df))
    c2.metric("Total Borrowers", f"{df['Borrowers'].sum():,}")
    c3.metric(
        "Loan Outstanding",
        f"Rs. {df['Loan Outstanding'].sum():,.0f}"
    )
    c4.metric(
        "Overdue Amount",
        f"Rs. {df['Overdue Amount'].sum():,.0f}"
    )

    st.subheader("Branch-wise Recovery Performance")

    st.bar_chart(
        df.set_index("Branch")[["Overdue Amount", "Recovery"]]
    )

    st.subheader("Branch Summary")

    st.dataframe(df, use_container_width=True)

elif menu == "Overdue Portfolio":

    st.header("Overdue Portfolio")

    st.dataframe(df, use_container_width=True)

elif menu == "Recovery Tracking":

    st.header("Recovery Tracking")

    branch = st.selectbox("Select Branch", df["Branch"])

    amount = st.number_input(
        "Recovery Amount (Rs.)",
        min_value=0,
        step=1000
    )

    remarks = st.text_area("Recovery Remarks")

    if st.button("Submit Recovery"):

        st.success("Recovery Entry Preview Successful!")

        st.write("Branch:", branch)
        st.write("Amount:", amount)
        st.write("Remarks:", remarks)

elif menu == "Branch Performance":

    st.header("Branch Performance")

    st.dataframe(
        df[["Branch", "Borrowers", "Overdue Amount", "Recovery"]],
        use_container_width=True
    )

elif menu == "Reports":

    st.header("Recovery Reports")

    csv = df.to_csv(index=False).encode("utf-8-sig")

    st.download_button(
        "Download Excel-compatible CSV",
        csv,
        "recovery_report.csv",
        "text/csv"
    )

st.divider()

st.caption(
    "NMB Recovery Management System | Initial Prototype"
)
