import hashlib
import sqlite3
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Optional

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


DB_PATH = Path(__file__).with_name("expenses.db")
CATEGORIES = ["Food", "Travel", "Bills", "Shopping", "Others"]
CHART_COLORS = ["#1d4ed8", "#0f766e", "#f59e0b", "#ef4444", "#8b5cf6"]
CATEGORY_KEYWORDS = {
    "Food": ["food", "restaurant", "lunch", "dinner", "breakfast", "snack", "grocery", "zomato", "swiggy", "cafe"],
    "Travel": ["uber", "ola", "cab", "bus", "metro", "fuel", "petrol", "diesel", "train", "travel", "flight"],
    "Bills": ["electricity", "water", "rent", "internet", "wifi", "bill", "recharge", "emi", "gas"],
    "Shopping": ["amazon", "flipkart", "shirt", "shoe", "shopping", "dress", "bag", "mall", "store"],
}


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    return connection


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def table_columns(connection: sqlite3.Connection, table_name: str) -> list[str]:
    rows = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    return [row[1] for row in rows]


def initialize_database() -> None:
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL CHECK(amount >= 0),
                category TEXT NOT NULL,
                expense_date TEXT NOT NULL,
                description TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        expense_columns = table_columns(connection, "expenses")
        if expense_columns and ("user_id" not in expense_columns or "source" not in expense_columns):
            connection.execute("ALTER TABLE expenses RENAME TO expenses_legacy_backup")
            connection.execute(
                """
                CREATE TABLE expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount REAL NOT NULL CHECK(amount >= 0),
                    category TEXT NOT NULL,
                    expense_date TEXT NOT NULL,
                    description TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'manual',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                )
                """
            )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS recurring_expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                interval_days INTEGER NOT NULL,
                next_due_date TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        recurring_columns = table_columns(connection, "recurring_expenses")
        if recurring_columns and "user_id" not in recurring_columns:
            connection.execute("ALTER TABLE recurring_expenses RENAME TO recurring_expenses_legacy_backup")
            connection.execute(
                """
                CREATE TABLE recurring_expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL,
                    interval_days INTEGER NOT NULL,
                    next_due_date TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                )
                """
            )
        connection.commit()


def create_user(name: str, email: str, password: str) -> tuple[bool, str]:
    try:
        with get_connection() as connection:
            connection.execute(
                """
                INSERT INTO users (name, email, password_hash, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (name.strip(), email.strip().lower(), hash_password(password), datetime.now().isoformat(timespec="seconds")),
            )
            connection.commit()
        return True, "Account created successfully. Please log in."
    except sqlite3.IntegrityError:
        return False, "This email is already registered."


def authenticate_user(email: str, password: str) -> Optional[dict]:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, name, email FROM users WHERE email = ? AND password_hash = ?",
            (email.strip().lower(), hash_password(password)),
        ).fetchone()
    return dict(row) if row else None


def add_expense(user_id: int, amount: float, category: str, expense_date: date, description: str, source: str = "manual") -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO expenses (user_id, amount, category, expense_date, description, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(user_id),
                float(amount),
                category,
                expense_date.isoformat(),
                description.strip(),
                source,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        connection.commit()


def update_expense(expense_id: int, amount: float, category: str, expense_date: date, description: str) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE expenses
            SET amount = ?, category = ?, expense_date = ?, description = ?
            WHERE id = ?
            """,
            (float(amount), category, expense_date.isoformat(), description.strip(), int(expense_id)),
        )
        connection.commit()


def delete_expense(expense_id: int) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM expenses WHERE id = ?", (int(expense_id),))
        connection.commit()


def add_recurring_expense(user_id: int, amount: float, category: str, description: str, interval_days: int, next_due_date: date) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO recurring_expenses (user_id, amount, category, description, interval_days, next_due_date, active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                int(user_id),
                float(amount),
                category,
                description.strip(),
                int(interval_days),
                next_due_date.isoformat(),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        connection.commit()


def update_recurring_status(recurring_id: int, active: bool) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE recurring_expenses SET active = ? WHERE id = ?",
            (1 if active else 0, int(recurring_id)),
        )
        connection.commit()


def fetch_expenses(user_id: int) -> pd.DataFrame:
    with get_connection() as connection:
        dataframe = pd.read_sql_query(
            """
            SELECT id, user_id, amount, category, expense_date, description, source, created_at
            FROM expenses
            WHERE user_id = ?
            ORDER BY expense_date DESC, id DESC
            """,
            connection,
            params=(int(user_id),),
        )

    if dataframe.empty:
        return pd.DataFrame(columns=["id", "user_id", "amount", "category", "expense_date", "description", "source", "created_at"])

    dataframe["expense_date"] = pd.to_datetime(dataframe["expense_date"])
    dataframe["created_at"] = pd.to_datetime(dataframe["created_at"])
    dataframe["month"] = dataframe["expense_date"].dt.to_period("M").astype(str)
    dataframe["weekday"] = dataframe["expense_date"].dt.day_name()
    return dataframe


def fetch_recurring_expenses(user_id: int) -> pd.DataFrame:
    with get_connection() as connection:
        dataframe = pd.read_sql_query(
            """
            SELECT id, user_id, amount, category, description, interval_days, next_due_date, active, created_at
            FROM recurring_expenses
            WHERE user_id = ?
            ORDER BY next_due_date ASC, id DESC
            """,
            connection,
            params=(int(user_id),),
        )

    if dataframe.empty:
        return pd.DataFrame(columns=["id", "user_id", "amount", "category", "description", "interval_days", "next_due_date", "active", "created_at"])

    dataframe["next_due_date"] = pd.to_datetime(dataframe["next_due_date"])
    dataframe["created_at"] = pd.to_datetime(dataframe["created_at"])
    return dataframe


def process_recurring_expenses(user_id: int) -> int:
    recurring_df = fetch_recurring_expenses(user_id)
    if recurring_df.empty:
        return 0

    created_count = 0
    today = date.today()
    with get_connection() as connection:
        for row in recurring_df.itertuples():
            if int(row.active) != 1:
                continue
            next_due = row.next_due_date.date()
            while next_due <= today:
                connection.execute(
                    """
                    INSERT INTO expenses (user_id, amount, category, expense_date, description, source, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(user_id),
                        float(row.amount),
                        row.category,
                        next_due.isoformat(),
                        row.description,
                        "recurring",
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
                next_due = next_due + timedelta(days=int(row.interval_days))
                created_count += 1

            connection.execute(
                "UPDATE recurring_expenses SET next_due_date = ? WHERE id = ?",
                (next_due.isoformat(), int(row.id)),
            )
        connection.commit()

    return created_count


def detect_smart_category(description: str) -> str:
    text = description.strip().lower()
    if not text:
        return "Others"
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            return category
    return "Others"


def filter_expenses(
    dataframe: pd.DataFrame,
    selected_category: str,
    start_date: date,
    end_date: date,
    keyword: str,
    amount_range: tuple[float, float],
) -> pd.DataFrame:
    if dataframe.empty:
        return dataframe.copy()

    filtered_df = dataframe.copy()
    filtered_df = filtered_df[
        (filtered_df["expense_date"].dt.date >= start_date)
        & (filtered_df["expense_date"].dt.date <= end_date)
        & (filtered_df["amount"] >= amount_range[0])
        & (filtered_df["amount"] <= amount_range[1])
    ]

    if selected_category != "All":
        filtered_df = filtered_df[filtered_df["category"] == selected_category]

    if keyword.strip():
        filtered_df = filtered_df[filtered_df["description"].str.contains(keyword.strip(), case=False, na=False)]

    return filtered_df.sort_values(by=["expense_date", "id"], ascending=[False, False])


def calculate_total_expense(dataframe: pd.DataFrame) -> float:
    return float(dataframe["amount"].sum()) if not dataframe.empty else 0.0


def calculate_category_summary(dataframe: pd.DataFrame) -> pd.DataFrame:
    if dataframe.empty:
        return pd.DataFrame(columns=["Category", "Total Amount", "Share %"])

    summary_df = (
        dataframe.groupby("category", as_index=False)["amount"]
        .sum()
        .rename(columns={"category": "Category", "amount": "Total Amount"})
        .sort_values(by="Total Amount", ascending=False)
    )
    total_amount = summary_df["Total Amount"].sum()
    summary_df["Share %"] = np.where(total_amount > 0, (summary_df["Total Amount"] / total_amount) * 100, 0.0).round(2)
    return summary_df


def calculate_monthly_summary(dataframe: pd.DataFrame) -> pd.DataFrame:
    if dataframe.empty:
        return pd.DataFrame(columns=["Month", "Total Amount"])

    return (
        dataframe.groupby("month", as_index=False)["amount"]
        .sum()
        .rename(columns={"month": "Month", "amount": "Total Amount"})
        .sort_values(by="Month")
    )


def calculate_weekday_summary(dataframe: pd.DataFrame) -> pd.DataFrame:
    if dataframe.empty:
        return pd.DataFrame(columns=["Weekday", "Total Amount"])

    weekday_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    summary_df = (
        dataframe.groupby("weekday", as_index=False)["amount"]
        .sum()
        .rename(columns={"weekday": "Weekday", "amount": "Total Amount"})
    )
    summary_df["Weekday"] = pd.Categorical(summary_df["Weekday"], categories=weekday_order, ordered=True)
    return summary_df.sort_values("Weekday")


def calculate_budget_status(total_expense: float, budget_limit: float) -> dict:
    if budget_limit <= 0:
        return {"ratio": 0.0, "remaining": 0.0, "state": "not_set"}

    ratio = total_expense / budget_limit
    remaining = budget_limit - total_expense
    if ratio >= 1:
        state = "exceeded"
    elif ratio >= 0.85:
        state = "warning"
    else:
        state = "healthy"
    return {"ratio": ratio, "remaining": remaining, "state": state}


def predict_next_month_expense(monthly_summary_df: pd.DataFrame) -> Optional[float]:
    if monthly_summary_df.empty:
        return None

    values = monthly_summary_df["Total Amount"].astype(float).to_numpy()
    if len(values) == 1:
        return float(values[-1])

    x_values = np.arange(len(values), dtype=float)
    slope, intercept = np.polyfit(x_values, values, 1)
    regression_prediction = (slope * float(len(values))) + intercept

    recent_window = values[-3:] if len(values) >= 3 else values
    weighted_average_prediction = np.average(recent_window, weights=np.arange(1, len(recent_window) + 1))

    prediction = (0.6 * weighted_average_prediction) + (0.4 * regression_prediction)
    return max(0.0, float(prediction))


def calculate_smart_insights(filtered_df: pd.DataFrame, full_df: pd.DataFrame, recurring_df: pd.DataFrame) -> list[dict]:
    if filtered_df.empty:
        return []

    insights = []
    avg_amount = float(filtered_df["amount"].mean())
    top_expense = filtered_df.loc[filtered_df["amount"].idxmax()]
    insights.append(
        {
            "title": "Biggest Expense",
            "value": format_currency(float(top_expense["amount"])),
            "text": f"{top_expense['description']} in {top_expense['category']}",
        }
    )

    category_summary_df = calculate_category_summary(filtered_df)
    if not category_summary_df.empty:
        top_category = category_summary_df.iloc[0]
        insights.append(
            {
                "title": "Top Category",
                "value": top_category["Category"],
                "text": f"{top_category['Share %']:.1f}% of your selected spending",
            }
        )

    if avg_amount > 0:
        high_value_count = int((filtered_df["amount"] > avg_amount).sum())
        insights.append(
            {
                "title": "High Value Transactions",
                "value": str(high_value_count),
                "text": "expenses are above your average transaction amount",
            }
        )

    monthly_summary_df = calculate_monthly_summary(full_df)
    if len(monthly_summary_df) >= 2:
        current_value = float(monthly_summary_df.iloc[-1]["Total Amount"])
        previous_value = float(monthly_summary_df.iloc[-2]["Total Amount"])
        if previous_value > 0:
            percent_change = ((current_value - previous_value) / previous_value) * 100
            insights.append(
                {
                    "title": "Monthly Change",
                    "value": f"{percent_change:+.1f}%",
                    "text": "compared with your previous month spending",
                }
            )

    if not recurring_df.empty:
        next_due = recurring_df[recurring_df["active"] == 1]["next_due_date"].min()
        if pd.notna(next_due):
            insights.append(
                {
                    "title": "Next Recurring Due",
                    "value": next_due.strftime("%d %b"),
                    "text": "your next recurring expense is scheduled soon",
                }
            )

    return insights[:5]


def generate_alerts(filtered_df: pd.DataFrame, full_df: pd.DataFrame, recurring_df: pd.DataFrame, budget_limit: float) -> list[tuple[str, str]]:
    alerts = []
    total_expense = calculate_total_expense(filtered_df)
    budget_status = calculate_budget_status(total_expense, budget_limit)

    if budget_status["state"] == "exceeded":
        alerts.append(("error", f"Budget exceeded by {format_currency(abs(budget_status['remaining']))}."))
    elif budget_status["state"] == "warning":
        alerts.append(("warning", f"Budget almost reached. Only {format_currency(budget_status['remaining'])} left."))

    if not recurring_df.empty:
        due_soon_df = recurring_df[
            (recurring_df["active"] == 1)
            & (recurring_df["next_due_date"].dt.date <= (date.today() + timedelta(days=3)))
        ]
        if not due_soon_df.empty:
            alerts.append(("info", f"{len(due_soon_df)} recurring expense(s) are due within the next 3 days."))

    monthly_summary_df = calculate_monthly_summary(full_df)
    if len(monthly_summary_df) >= 2:
        current_value = float(monthly_summary_df.iloc[-1]["Total Amount"])
        previous_value = float(monthly_summary_df.iloc[-2]["Total Amount"])
        if previous_value > 0 and current_value > previous_value * 1.25:
            alerts.append(("warning", "This month spending is more than 25% higher than last month."))

    return alerts


def prepare_download_data(dataframe: pd.DataFrame) -> bytes:
    export_df = dataframe.copy()
    if not export_df.empty:
        export_df["expense_date"] = export_df["expense_date"].dt.strftime("%Y-%m-%d")
        export_df["created_at"] = export_df["created_at"].dt.strftime("%Y-%m-%d %H:%M:%S")
    return export_df.to_csv(index=False).encode("utf-8")


def build_pdf_report(user_name: str, filtered_df: pd.DataFrame, category_summary_df: pd.DataFrame, monthly_summary_df: pd.DataFrame) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("Smart Expense Tracker Report", styles["Title"]))
    story.append(Paragraph(f"User: {user_name}", styles["Normal"]))
    story.append(Paragraph(f"Generated on: {datetime.now().strftime('%d-%m-%Y %H:%M')}", styles["Normal"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph(f"Total Expenses: {format_currency(calculate_total_expense(filtered_df))}", styles["Heading3"]))
    story.append(Spacer(1, 10))

    if not category_summary_df.empty:
        category_table_data = [["Category", "Total Amount", "Share %"]]
        for _, row in category_summary_df.iterrows():
            category_table_data.append([row["Category"], format_currency(float(row["Total Amount"])), f"{float(row['Share %']):.2f}%"])
        category_table = Table(category_table_data)
        category_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d4ed8")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 1), (-1, -1), colors.whitesmoke),
        ]))
        story.append(Paragraph("Category Summary", styles["Heading3"]))
        story.append(category_table)
        story.append(Spacer(1, 12))

    if not monthly_summary_df.empty:
        monthly_table_data = [["Month", "Total Amount"]]
        for _, row in monthly_summary_df.iterrows():
            monthly_table_data.append([row["Month"], format_currency(float(row["Total Amount"]))])
        monthly_table = Table(monthly_table_data)
        monthly_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
        ]))
        story.append(Paragraph("Monthly Summary", styles["Heading3"]))
        story.append(monthly_table)
        story.append(Spacer(1, 12))

    if not filtered_df.empty:
        recent_data = [["Date", "Category", "Description", "Amount"]]
        recent_df = filtered_df.sort_values(by=["expense_date", "id"], ascending=[False, False]).head(12)
        for row in recent_df.itertuples():
            recent_data.append([
                row.expense_date.strftime("%Y-%m-%d"),
                row.category,
                row.description[:28],
                format_currency(float(row.amount)),
            ])
        recent_table = Table(recent_data)
        recent_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7c3aed")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ]))
        story.append(Paragraph("Recent Expenses", styles["Heading3"]))
        story.append(recent_table)

    document.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


def format_currency(value: float) -> str:
    return f"Rs. {value:,.2f}"


def create_category_bar_chart(summary_df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(7, 4))
    if summary_df.empty:
        ax.text(0.5, 0.5, "No expense data available", ha="center", va="center")
        ax.axis("off")
        return fig

    ax.bar(summary_df["Category"], summary_df["Total Amount"], color=CHART_COLORS[: len(summary_df)])
    ax.set_title("Category-wise Expenses", fontsize=14, weight="bold")
    ax.set_xlabel("Category")
    ax.set_ylabel("Amount")
    ax.grid(axis="y", linestyle="--", alpha=0.25)
    plt.xticks(rotation=15)
    plt.tight_layout()
    return fig


def create_category_pie_chart(summary_df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(6, 4))
    if summary_df.empty:
        ax.text(0.5, 0.5, "No expense data available", ha="center", va="center")
        ax.axis("off")
        return fig

    ax.pie(
        summary_df["Total Amount"],
        labels=summary_df["Category"],
        autopct="%1.1f%%",
        startangle=120,
        colors=CHART_COLORS[: len(summary_df)],
        wedgeprops={"linewidth": 2, "edgecolor": "white"},
    )
    ax.set_title("Expense Distribution", fontsize=14, weight="bold")
    plt.tight_layout()
    return fig


def create_monthly_trend_chart(monthly_summary_df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(7, 4))
    if monthly_summary_df.empty:
        ax.text(0.5, 0.5, "No monthly data available", ha="center", va="center")
        ax.axis("off")
        return fig

    x_positions = np.arange(len(monthly_summary_df))
    ax.plot(x_positions, monthly_summary_df["Total Amount"], marker="o", linewidth=2.8, color="#0f766e")
    ax.fill_between(x_positions, monthly_summary_df["Total Amount"], alpha=0.12, color="#0f766e")
    ax.set_title("Monthly Expense Trend", fontsize=14, weight="bold")
    ax.set_xlabel("Month")
    ax.set_ylabel("Amount")
    ax.set_xticks(x_positions)
    ax.set_xticklabels(monthly_summary_df["Month"], rotation=20)
    ax.grid(True, linestyle="--", alpha=0.25)
    plt.tight_layout()
    return fig


def create_weekday_chart(weekday_summary_df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(7, 4))
    if weekday_summary_df.empty:
        ax.text(0.5, 0.5, "No weekday data available", ha="center", va="center")
        ax.axis("off")
        return fig

    ax.barh(weekday_summary_df["Weekday"].astype(str), weekday_summary_df["Total Amount"], color="#7c3aed")
    ax.set_title("Weekday Spending Pattern", fontsize=14, weight="bold")
    ax.set_xlabel("Amount")
    ax.grid(axis="x", linestyle="--", alpha=0.25)
    plt.tight_layout()
    return fig


def create_kpi_trend_chart(monthly_summary_df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(7, 2.8))
    if monthly_summary_df.empty:
        ax.text(0.5, 0.5, "No KPI trend data available", ha="center", va="center")
        ax.axis("off")
        return fig

    values = monthly_summary_df["Total Amount"].to_numpy()
    x_positions = np.arange(len(values))
    ax.plot(x_positions, values, marker="o", linewidth=2.5, color="#1d4ed8")
    ax.scatter(x_positions, values, s=60, color="#f59e0b")
    ax.set_title("KPI Trend Snapshot", fontsize=13, weight="bold")
    ax.set_xticks(x_positions)
    ax.set_xticklabels(monthly_summary_df["Month"], rotation=20)
    ax.grid(True, linestyle="--", alpha=0.25)
    plt.tight_layout()
    return fig


def apply_custom_styling() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(37, 99, 235, 0.08), transparent 25%),
                radial-gradient(circle at 90% 10%, rgba(15, 118, 110, 0.08), transparent 18%),
                linear-gradient(180deg, #f8fbff 0%, #eef4ff 100%);
        }
        .main .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1280px;
        }
        div[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
        }
        div[data-testid="stSidebar"] * {
            color: #f8fafc;
        }
        div[data-testid="stMetric"] {
            background: rgba(255, 255, 255, 0.96);
            border: 1px solid rgba(59, 130, 246, 0.1);
            padding: 1rem;
            border-radius: 18px;
            box-shadow: 0 14px 30px rgba(15, 23, 42, 0.06);
        }
        .hero-card {
            background: linear-gradient(135deg, #0f172a 0%, #1d4ed8 100%);
            color: white;
            border-radius: 24px;
            padding: 1.6rem 1.8rem;
            box-shadow: 0 22px 50px rgba(29, 78, 216, 0.22);
            margin-bottom: 1rem;
        }
        .hero-title {
            font-size: 2rem;
            font-weight: 800;
            margin-bottom: 0.35rem;
        }
        .hero-subtitle {
            font-size: 1rem;
            opacity: 0.88;
        }
        .dashboard-card {
            background: rgba(255, 255, 255, 0.94);
            border-radius: 22px;
            padding: 1.2rem 1.35rem;
            border: 1px solid rgba(148, 163, 184, 0.16);
            box-shadow: 0 16px 36px rgba(15, 23, 42, 0.06);
            margin-bottom: 1rem;
        }
        .insight-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 0.9rem;
            margin-top: 0.4rem;
        }
        .insight-card {
            background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
            border: 1px solid rgba(59, 130, 246, 0.12);
            border-radius: 20px;
            padding: 1rem;
        }
        .insight-label {
            color: #64748b;
            font-size: 0.82rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }
        .insight-value {
            color: #0f172a;
            font-size: 1.35rem;
            font-weight: 800;
            margin: 0.3rem 0;
        }
        .insight-text {
            color: #475569;
            font-size: 0.92rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def initialize_session_state() -> None:
    st.session_state.setdefault("current_user", None)
    st.session_state.setdefault("auth_mode", "Login")
    st.session_state.setdefault("auto_category", "Others")


def render_auth_page() -> None:
    st.markdown(
        """
        <div class="hero-card">
            <div class="hero-title">Smart Expense Tracker</div>
            <div class="hero-subtitle">
                Secure login, insightful analytics, recurring expenses, alerts, prediction, and export features.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.session_state["auth_mode"] = st.radio("Choose Access", ["Login", "Sign Up"], horizontal=True)
    with st.form("auth_form"):
        if st.session_state["auth_mode"] == "Sign Up":
            name = st.text_input("Full Name")
        else:
            name = ""
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button(st.session_state["auth_mode"], use_container_width=True)

        if submitted:
            if st.session_state["auth_mode"] == "Sign Up":
                if not name.strip() or not email.strip() or not password.strip():
                    st.error("Please fill all fields.")
                elif len(password) < 6:
                    st.error("Password should be at least 6 characters.")
                else:
                    success, message = create_user(name, email, password)
                    if success:
                        st.success(message)
                        st.session_state["auth_mode"] = "Login"
                    else:
                        st.error(message)
            else:
                user = authenticate_user(email, password)
                if user:
                    st.session_state["current_user"] = user
                    st.success("Login successful.")
                    st.rerun()
                else:
                    st.error("Invalid email or password.")


def render_hero(dataframe: pd.DataFrame, user_name: str) -> None:
    total_records = len(dataframe)
    total_amount = calculate_total_expense(dataframe)
    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-title">Welcome, {user_name}</div>
            <div class="hero-subtitle">
                You have <b>{total_records}</b> expense records worth <b>{format_currency(total_amount)}</b>.
                Explore KPI charts, smart insights, recurring reminders, and exports from one dashboard.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_cards(insights: list[dict]) -> None:
    if not insights:
        st.info("Add more data to unlock smart insights.")
        return

    html = ['<div class="insight-grid">']
    for insight in insights:
        html.append(
            f"""
            <div class="insight-card">
                <div class="insight-label">{insight['title']}</div>
                <div class="insight-value">{insight['value']}</div>
                <div class="insight-text">{insight['text']}</div>
            </div>
            """
        )
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def render_alerts(alerts: list[tuple[str, str]]) -> None:
    for alert_type, message in alerts:
        if alert_type == "error":
            st.error(message)
        elif alert_type == "warning":
            st.warning(message)
        else:
            st.info(message)


def render_add_expense_page(user_id: int, dataframe: pd.DataFrame) -> None:
    st.subheader("Add Expense")
    st.write("Add manual expenses and use smart category detection based on your description.")

    with st.form("add_expense_form", clear_on_submit=True):
        form_col1, form_col2 = st.columns(2)
        with form_col1:
            amount = st.number_input("Amount", min_value=0.0, step=1.0, format="%.2f")
            description = st.text_input("Description", placeholder="Example: Uber ride to office")
        with form_col2:
            expense_date = st.date_input("Date", value=date.today())
            auto_detect = st.checkbox("Auto detect category", value=True)

        suggested_category = detect_smart_category(description) if auto_detect else "Others"
        category = st.selectbox("Category", CATEGORIES, index=CATEGORIES.index(suggested_category))
        st.caption(f"Smart category suggestion: {suggested_category}")

        submitted = st.form_submit_button("Save Expense", use_container_width=True)
        if submitted:
            if not description.strip():
                st.error("Description is required.")
            elif amount <= 0:
                st.error("Amount must be greater than 0.")
            else:
                final_category = suggested_category if auto_detect else category
                add_expense(user_id, amount, final_category, expense_date, description, source="manual")
                st.success("Expense added successfully.")
                st.rerun()

    st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
    st.markdown("#### Recent Expenses")
    if dataframe.empty:
        st.info("No expenses added yet.")
    else:
        preview_df = dataframe[["expense_date", "category", "description", "amount", "source"]].copy().head(8)
        preview_df["expense_date"] = preview_df["expense_date"].dt.strftime("%Y-%m-%d")
        preview_df["amount"] = preview_df["amount"].map(format_currency)
        st.table(preview_df)
    st.markdown("</div>", unsafe_allow_html=True)


def render_recurring_section(user_id: int, recurring_df: pd.DataFrame) -> None:
    st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
    st.markdown("#### Recurring Expenses")

    with st.form("recurring_form", clear_on_submit=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            amount = st.number_input("Recurring Amount", min_value=0.0, step=1.0, format="%.2f", key="rec_amount")
            category = st.selectbox("Recurring Category", CATEGORIES, key="rec_category")
        with col2:
            description = st.text_input("Recurring Description", key="rec_description")
            interval_days = st.selectbox("Repeat Every", [7, 15, 30], format_func=lambda x: f"{x} days", key="rec_interval")
        with col3:
            next_due_date = st.date_input("Next Due Date", value=date.today(), key="rec_due")

        submitted = st.form_submit_button("Add Recurring Expense", use_container_width=True)
        if submitted:
            if not description.strip():
                st.error("Recurring description is required.")
            elif amount <= 0:
                st.error("Amount must be greater than 0.")
            else:
                add_recurring_expense(user_id, amount, category, description, interval_days, next_due_date)
                st.success("Recurring expense added.")
                st.rerun()

    if recurring_df.empty:
        st.info("No recurring expenses added yet.")
    else:
        display_df = recurring_df.copy()
        display_df["next_due_date"] = display_df["next_due_date"].dt.strftime("%Y-%m-%d")
        display_df["amount"] = display_df["amount"].map(format_currency)
        display_df["status"] = display_df["active"].map(lambda value: "Active" if int(value) == 1 else "Paused")
        st.dataframe(
            display_df[["id", "description", "category", "amount", "interval_days", "next_due_date", "status"]],
            use_container_width=True,
            hide_index=True,
        )

        recurring_id = st.selectbox("Select recurring expense to pause/resume", display_df["id"].tolist())
        selected_state = bool(int(display_df.loc[display_df["id"] == recurring_id, "active"].iloc[0]))
        button_label = "Pause Selected" if selected_state else "Resume Selected"
        if st.button(button_label, use_container_width=True):
            update_recurring_status(int(recurring_id), not selected_state)
            st.success("Recurring expense updated.")
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


def render_dashboard_page(user: dict, dataframe: pd.DataFrame, recurring_df: pd.DataFrame) -> None:
    st.subheader("View Dashboard")

    if dataframe.empty:
        st.info("No expenses found yet. You can still set up recurring expenses now.")
        render_recurring_section(int(user["id"]), recurring_df)
        return

    min_date = dataframe["expense_date"].min().date()
    max_date = dataframe["expense_date"].max().date()
    min_amount = float(dataframe["amount"].min())
    max_amount = float(dataframe["amount"].max())

    st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
    st.markdown("#### Filters")
    filter_col1, filter_col2, filter_col3, filter_col4 = st.columns(4)
    with filter_col1:
        selected_category = st.selectbox("Category", ["All"] + CATEGORIES)
    with filter_col2:
        start_date = st.date_input("Start Date", value=min_date, min_value=min_date, max_value=max_date)
    with filter_col3:
        end_date = st.date_input("End Date", value=max_date, min_value=min_date, max_value=max_date)
    with filter_col4:
        keyword = st.text_input("Search Description", placeholder="Search by keyword")
    amount_range = st.slider("Amount Range", min_value=min_amount, max_value=max_amount, value=(min_amount, max_amount))
    st.markdown("</div>", unsafe_allow_html=True)

    if start_date > end_date:
        st.error("Start date cannot be after end date.")
        return

    filtered_df = filter_expenses(dataframe, selected_category, start_date, end_date, keyword, amount_range)
    category_summary_df = calculate_category_summary(filtered_df)
    monthly_summary_df = calculate_monthly_summary(filtered_df)
    weekday_summary_df = calculate_weekday_summary(filtered_df)
    full_monthly_summary_df = calculate_monthly_summary(dataframe)

    budget_limit = st.sidebar.number_input("Monthly Budget Limit", min_value=0.0, value=20000.0, step=500.0, format="%.2f")
    total_expense = calculate_total_expense(filtered_df)
    average_expense = float(filtered_df["amount"].mean()) if not filtered_df.empty else 0.0
    predicted_expense = predict_next_month_expense(full_monthly_summary_df)
    savings_goal_gap = max(0.0, budget_limit - total_expense) if budget_limit > 0 else 0.0

    metric_col1, metric_col2, metric_col3, metric_col4 = st.columns(4)
    metric_col1.metric("Total Expense", format_currency(total_expense))
    metric_col2.metric("Transactions", str(len(filtered_df)))
    metric_col3.metric("Avg Transaction", format_currency(average_expense))
    metric_col4.metric("Predicted Next Month", format_currency(predicted_expense) if predicted_expense is not None else "Need more data")

    metric_col5, metric_col6 = st.columns(2)
    metric_col5.metric("Active Recurring", str(int((recurring_df["active"] == 1).sum()) if not recurring_df.empty else 0))
    metric_col6.metric("Budget Gap", format_currency(savings_goal_gap))

    render_alerts(generate_alerts(filtered_df, dataframe, recurring_df, budget_limit))

    overview_tab, charts_tab, export_tab, manage_tab = st.tabs(["Overview", "Charts", "Exports", "Manage"])

    with overview_tab:
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("#### Smart Insights")
        render_insight_cards(calculate_smart_insights(filtered_df, dataframe, recurring_df))
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("#### KPI Trend Chart")
        st.pyplot(create_kpi_trend_chart(full_monthly_summary_df), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("#### Category Summary")
        if category_summary_df.empty:
            st.info("No category summary available.")
        else:
            display_df = category_summary_df.copy()
            display_df["Total Amount"] = display_df["Total Amount"].map(format_currency)
            display_df["Share %"] = display_df["Share %"].map(lambda value: f"{value:.2f}%")
            st.table(display_df)
        st.markdown("</div>", unsafe_allow_html=True)

    with charts_tab:
        chart_col1, chart_col2 = st.columns(2)
        with chart_col1:
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
            st.pyplot(create_category_bar_chart(category_summary_df), use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
        with chart_col2:
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
            st.pyplot(create_category_pie_chart(category_summary_df), use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        chart_col3, chart_col4 = st.columns(2)
        with chart_col3:
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
            st.pyplot(create_monthly_trend_chart(monthly_summary_df), use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
        with chart_col4:
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
            st.pyplot(create_weekday_chart(weekday_summary_df), use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

    with export_tab:
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("#### Export Reports")
        if filtered_df.empty:
            st.info("No filtered data available for export.")
        else:
            st.download_button(
                "Download CSV",
                data=prepare_download_data(filtered_df),
                file_name="expense_report.csv",
                mime="text/csv",
                use_container_width=True,
            )
            st.download_button(
                "Download PDF",
                data=build_pdf_report(user["name"], filtered_df, category_summary_df, monthly_summary_df),
                file_name="expense_report.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

    with manage_tab:
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("#### Expenses Table")
        if filtered_df.empty:
            st.info("No expenses match the current filters.")
        else:
            sort_option = st.selectbox("Sort By", ["Newest First", "Oldest First", "Highest Amount", "Lowest Amount"])
            table_df = filtered_df.copy()
            if sort_option == "Oldest First":
                table_df = table_df.sort_values(by=["expense_date", "id"], ascending=[True, True])
            elif sort_option == "Highest Amount":
                table_df = table_df.sort_values(by=["amount", "expense_date"], ascending=[False, False])
            elif sort_option == "Lowest Amount":
                table_df = table_df.sort_values(by=["amount", "expense_date"], ascending=[True, False])

            display_df = table_df[["id", "expense_date", "category", "description", "amount", "source"]].copy()
            display_df["expense_date"] = display_df["expense_date"].dt.strftime("%Y-%m-%d")
            display_df["amount"] = display_df["amount"].map(format_currency)
            st.dataframe(display_df, use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)

        render_edit_delete_section(dataframe)
        render_recurring_section(int(user["id"]), recurring_df)


def render_edit_delete_section(dataframe: pd.DataFrame) -> None:
    st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
    st.markdown("#### Edit or Delete Expense")
    if dataframe.empty:
        st.info("No records available for editing.")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    expense_options = {
        f"#{int(row.id)} | {row.expense_date.strftime('%Y-%m-%d')} | {row.category} | {row.description}": int(row.id)
        for row in dataframe.sort_values(by=["expense_date", "id"], ascending=[False, False]).itertuples()
    }
    selected_label = st.selectbox("Select Expense", list(expense_options.keys()))
    selected_expense_id = expense_options[selected_label]
    selected_row = dataframe[dataframe["id"] == selected_expense_id].iloc[0]

    edit_col, delete_col = st.columns([3, 1])
    with edit_col:
        with st.form("edit_expense_form"):
            form_col1, form_col2 = st.columns(2)
            with form_col1:
                edit_amount = st.number_input("Edit Amount", min_value=0.0, value=float(selected_row["amount"]), step=1.0, format="%.2f")
                edit_category = st.selectbox("Edit Category", CATEGORIES, index=CATEGORIES.index(selected_row["category"]))
            with form_col2:
                edit_date = st.date_input("Edit Date", value=selected_row["expense_date"].date())
                edit_description = st.text_input("Edit Description", value=str(selected_row["description"]))
            update_submitted = st.form_submit_button("Update Expense", use_container_width=True)

            if update_submitted:
                if not edit_description.strip():
                    st.error("Description is required.")
                elif edit_amount <= 0:
                    st.error("Amount must be greater than 0.")
                else:
                    update_expense(selected_expense_id, edit_amount, edit_category, edit_date, edit_description)
                    st.success("Expense updated successfully.")
                    st.rerun()

    with delete_col:
        st.write("")
        st.write("")
        if st.button("Delete Expense", type="secondary", use_container_width=True):
            delete_expense(selected_expense_id)
            st.success("Expense deleted successfully.")
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


def main() -> None:
    st.set_page_config(page_title="Smart Expense Tracker", page_icon=":bar_chart:", layout="wide", initial_sidebar_state="expanded")
    apply_custom_styling()
    initialize_database()
    initialize_session_state()

    if not st.session_state["current_user"]:
        render_auth_page()
        return

    user = st.session_state["current_user"]
    new_recurring_count = process_recurring_expenses(int(user["id"]))
    if new_recurring_count > 0:
        st.success(f"{new_recurring_count} recurring expense(s) were auto-added.")

    dataframe = fetch_expenses(int(user["id"]))
    recurring_df = fetch_recurring_expenses(int(user["id"]))

    render_hero(dataframe, user["name"])

    st.sidebar.title("Navigation")
    page = st.sidebar.radio("Go to", ["Add Expense", "View Dashboard"])
    st.sidebar.markdown("---")
    st.sidebar.write(f"Logged in as: {user['name']}")
    if st.sidebar.button("Logout", use_container_width=True):
        st.session_state["current_user"] = None
        st.rerun()

    if page == "Add Expense":
        render_add_expense_page(int(user["id"]), dataframe)
    else:
        render_dashboard_page(user, dataframe, recurring_df)


if __name__ == "__main__":
    main()
