import streamlit as st
import os
import hmac
from dotenv import load_dotenv
from database import get_connection, init_db
from tools import update_order_status

load_dotenv()

st.set_page_config(
    page_title="SmartServe Admin",
    page_icon="📊",
    layout="wide"
)

st.title("📊 SmartServe AI - Admin Dashboard")

password = st.text_input(
    "Employee Password",
    type="password"
)

admin_password = os.getenv("ADMIN_PASSWORD")

if not admin_password:
    st.error("Admin password is not configured.")
    st.stop()

if not hmac.compare_digest(password, admin_password):
    st.warning("Please enter the employee password.")
    st.stop()

init_db()

def read_table(table):
    allowed_tables = [
        "customers",
        "services",
        "orders",
        "appointments",
        "tickets",
        "notifications",
        "handoffs"
    ]

    if table not in allowed_tables:
        return []

    conn = get_connection()

    try:
        rows = conn.execute(
            f"SELECT * FROM {table}"
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()

customers = read_table("customers")
orders = read_table("orders")
appointments = read_table("appointments")
tickets = read_table("tickets")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Customers", len(customers))
col2.metric("Orders", len(orders))
col3.metric("Appointments", len(appointments))
col4.metric("Complaints", len(tickets))

st.divider()

tabs = st.tabs([
    "Customers",
    "Services",
    "Orders",
    "Appointments",
    "Complaints",
    "Notifications",
    "Human Requests"
])

with tabs[0]:
    st.dataframe(customers)

with tabs[1]:
    st.dataframe(read_table("services"))

with tabs[2]:
    st.dataframe(orders)

    st.subheader("Update Order Status")

    order_id = st.number_input(
        "Order ID",
        min_value=1,
        step=1
    )

    status = st.selectbox(
        "New Status",
        ["Pending", "In Progress", "Completed"]
    )

    if st.button("Update Status"):
        result = update_order_status(
            int(order_id),
            status
        )

        print("TOOL: update_order_status")
        print("INPUT:", order_id, status)
        print("RESULT:", result)

        if result.get("success"):
            st.success("Order updated successfully!")
            st.rerun()
        else:
            st.error(result.get("error"))

with tabs[3]:
    st.dataframe(appointments)

with tabs[4]:
    st.dataframe(tickets)

with tabs[5]:
    st.dataframe(read_table("notifications"))

with tabs[6]:
    st.dataframe(read_table("handoffs"))