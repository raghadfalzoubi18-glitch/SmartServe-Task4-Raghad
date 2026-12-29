from database import get_connection
from datetime import datetime, timedelta


def search_customer(phone: str = "", email: str = ""):
    """Find a customer using their phone number or email."""

    if not phone and not email:
        return {"error": "Phone or email is required"}

    conn = get_connection()

    customer = conn.execute("""
        SELECT * FROM customers
        WHERE phone = ? OR email = ?
    """, (phone, email)).fetchone()

    conn.close()

    if customer:
        return dict(customer)

    return {"error": "Customer not found"}


def create_customer(name: str, phone: str, email: str):
    """Register a new customer."""

    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO customers (name, phone, email)
            VALUES (?, ?, ?)
        """, (name, phone, email))

        conn.commit()

        return {
            "success": True,
            "customer_id": cursor.lastrowid
        }

    except Exception:
        return {"error": "Customer could not be created"}

    finally:
        conn.close()


def update_customer(customer_id: int, name: str,
                    phone: str, email: str):
    """Update an existing customer's information."""

    conn = get_connection()

    try:
        cursor = conn.execute("""
            UPDATE customers
            SET name = ?, phone = ?, email = ?
            WHERE id = ?
        """, (name, phone, email, customer_id))

        conn.commit()

        if cursor.rowcount == 0:
            return {"error": "Customer not found"}

        return {"success": True}

    except Exception:
        return {"error": "Customer could not be updated"}

    finally:
        conn.close()
 
def get_available_slots(service_id: int, date: str):
    """Find available appointment times for a service.
    Date format: YYYY-MM-DD.
    """

    conn = get_connection()

    rows = conn.execute("""
        SELECT datetime FROM slots
        WHERE service_id = ?
        AND datetime LIKE ?
        AND available = 1
        AND datetime > ?
        ORDER BY datetime
    """, (
        service_id,
        date + "%",
        datetime.now().strftime("%Y-%m-%dT%H:%M")
    )).fetchall()

    conn.close()

    return {
        "date": date,
        "available_slots": [row["datetime"] for row in rows]
    }


def book_appointment(customer_id: int,
                     service_id: int,
                     appointment_datetime: str):
    """Book an appointment only after customer confirmation.
    Datetime format: YYYY-MM-DDTHH:MM.
    """

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        if appointment_datetime <= datetime.now().strftime(
            "%Y-%m-%dT%H:%M"
        ):
            return {"error": "Cannot book a past appointment"}

        customer = conn.execute("""
            SELECT id FROM customers WHERE id = ?
        """, (customer_id,)).fetchone()

        if not customer:
            return {"error": "Customer not found"}

        slot = conn.execute("""
            UPDATE slots SET available = 0
            WHERE service_id = ?
            AND datetime = ?
            AND available = 1
        """, (service_id, appointment_datetime))

        if slot.rowcount == 0:
            return {"error": "Appointment is not available"}

        cursor = conn.execute("""
            INSERT INTO appointments
            (customer_id, service_id, datetime, status)
            VALUES (?, ?, ?, 'Booked')
        """, (
            customer_id,
            service_id,
            appointment_datetime
        ))

        conn.commit()

        return {
            "success": True,
            "appointment_id": cursor.lastrowid,
            "datetime": appointment_datetime,
            "message": "Appointment booked successfully"
        }

    except Exception:
        conn.rollback()
        return {"error": "Booking failed"}

    finally:
        conn.close()


def reschedule_appointment(appointment_id: int,
                           new_datetime: str):
    """Change an appointment after customer confirmation."""

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        if new_datetime <= datetime.now().strftime(
            "%Y-%m-%dT%H:%M"
        ):
            return {"error": "Cannot select a past appointment"}

        appointment = conn.execute("""
            SELECT * FROM appointments
            WHERE id = ? AND status = 'Booked'
        """, (appointment_id,)).fetchone()

        if not appointment:
            return {"error": "Appointment not found"}

        slot = conn.execute("""
            UPDATE slots SET available = 0
            WHERE service_id = ?
            AND datetime = ?
            AND available = 1
        """, (
            appointment["service_id"],
            new_datetime
        ))

        if slot.rowcount == 0:
            alternatives = conn.execute("""
                SELECT datetime FROM slots
                WHERE service_id = ?
                AND available = 1
                AND datetime > ?
                ORDER BY ABS(
                    julianday(datetime) - julianday(?)
                )
                LIMIT 3
            """, (
                appointment["service_id"],
                datetime.now().strftime("%Y-%m-%dT%H:%M"),
                new_datetime
            )).fetchall()

            return {
                "error": "New appointment is unavailable",
                "alternatives": [
                    row["datetime"] for row in alternatives
                ]
            }

        conn.execute("""
            UPDATE slots SET available = 1
            WHERE service_id = ? AND datetime = ?
        """, (
            appointment["service_id"],
            appointment["datetime"]
        ))

        conn.execute("""
            UPDATE appointments
            SET datetime = ?
            WHERE id = ?
        """, (new_datetime, appointment_id))

        conn.commit()

        return {
            "success": True,
            "appointment_id": appointment_id,
            "new_datetime": new_datetime
        }

    except Exception:
        conn.rollback()
        return {"error": "Rescheduling failed"}

    finally:
        conn.close()


def cancel_appointment(appointment_id: int):
    """Cancel an appointment only after explicit confirmation."""

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        appointment = conn.execute("""
            SELECT * FROM appointments
            WHERE id = ? AND status = 'Booked'
        """, (appointment_id,)).fetchone()

        if not appointment:
            return {"error": "Appointment not found"}

        conn.execute("""
            UPDATE appointments
            SET status = 'Cancelled'
            WHERE id = ?
        """, (appointment_id,))

        conn.execute("""
            UPDATE slots
            SET available = 1
            WHERE service_id = ? AND datetime = ?
        """, (
            appointment["service_id"],
            appointment["datetime"]
        ))

        conn.commit()

        return {
            "success": True,
            "appointment_id": appointment_id,
            "message": "Appointment cancelled successfully"
        }

    except Exception:
        conn.rollback()
        return {"error": "Cancellation failed"}

    finally:
        conn.close()

def search_orders(order_id: int = 0, customer_id: int = 0):
    """Search for orders by order ID or customer ID."""

    conn = get_connection()

    if order_id:
        rows = conn.execute("""
            SELECT * FROM orders WHERE id = ?
        """, (order_id,)).fetchall()

    elif customer_id:
        rows = conn.execute("""
            SELECT * FROM orders WHERE customer_id = ?
        """, (customer_id,)).fetchall()

    else:
        conn.close()
        return {"error": "Order ID or customer ID required"}

    conn.close()

    return {"orders": [dict(row) for row in rows]}


def get_order_status(order_id: int):
    """Get the current status of an order."""

    conn = get_connection()

    order = conn.execute("""
        SELECT id, status FROM orders
        WHERE id = ?
    """, (order_id,)).fetchone()

    conn.close()

    if not order:
        return {"error": "Order not found"}

    return dict(order)


def update_order_status(order_id: int, status: str):
    """Update order status. Staff only."""

    if status not in ["Pending", "In Progress", "Completed"]:
        return {"error": "Invalid status"}

    conn = get_connection()

    try:
        cursor = conn.execute("""
            UPDATE orders SET status = ?
            WHERE id = ?
        """, (status, order_id))

        conn.commit()

        if cursor.rowcount == 0:
            return {"error": "Order not found"}

        return {"success": True, "status": status}

    finally:
        conn.close()        

def send_notification(customer_id: int, message: str):
    """Save a notification for a customer."""

    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO notifications
            (customer_id, message)
            VALUES (?, ?)
        """, (customer_id, message))

        conn.commit()

        return {
            "success": True,
            "notification_id": cursor.lastrowid
        }

    except Exception:
        return {"error": "Notification failed"}

    finally:
        conn.close()


def send_confirmation(customer_id: int, appointment_id: int):
    """Create a confirmation for a booked appointment."""

    conn = get_connection()

    appointment = conn.execute("""
        SELECT * FROM appointments
        WHERE id = ? AND customer_id = ?
        AND status = 'Booked'
    """, (appointment_id, customer_id)).fetchone()

    conn.close()

    if not appointment:
        return {"error": "Appointment not found"}

    message = (
        f"Appointment {appointment_id} confirmed. "
        f"Date: {appointment['datetime']}"
    )

    return send_notification(customer_id, message)


def send_reminder(appointment_id: int):
    """Create an appointment reminder."""

    conn = get_connection()

    appointment = conn.execute("""
        SELECT * FROM appointments
        WHERE id = ? AND status = 'Booked'
    """, (appointment_id,)).fetchone()

    conn.close()

    if not appointment:
        return {"error": "Appointment not found"}

    message = (
        f"Reminder: Your appointment is on "
        f"{appointment['datetime']}"
    )

    return send_notification(
        appointment["customer_id"],
        message
    )

def get_services(service_name: str = ""):
    """Return company services and their prices."""

    conn = get_connection()

    if service_name:
        rows = conn.execute("""
            SELECT * FROM services
            WHERE name LIKE ?
        """, ("%" + service_name + "%",)).fetchall()

    else:
        rows = conn.execute("""
            SELECT * FROM services
        """).fetchall()

    conn.close()

    if not rows:
        return {"error": "Service not available"}

    return {"services": [dict(row) for row in rows]}


def create_ticket(customer_id: int, description: str):
    """Register a customer complaint."""

    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO tickets
            (customer_id, description)
            VALUES (?, ?)
        """, (customer_id, description))

        conn.commit()

        return {
            "success": True,
            "ticket_id": cursor.lastrowid,
            "message": "Complaint registered successfully"
        }

    except Exception:
        return {"error": "Could not create ticket"}

    finally:
        conn.close()


def handoff_to_human(reason: str, customer_id: int = 0):
    """Register a request to speak with a human employee."""

    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO handoffs
            (customer_id, reason)
            VALUES (?, ?)
        """, (customer_id or None, reason))

        conn.commit()

        return {
            "success": True,
            "handoff_id": cursor.lastrowid,
            "message": "Request forwarded to staff queue"
        }

    except Exception:
        return {"error": "Handoff failed"}

    finally:
        conn.close()