from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Bakery performance dashboard",
    page_icon=":material/bakery_dining:",
    layout="wide",
)


def normalize_csv(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(axis=1, how="all").copy()
    df.columns = [str(column).strip() for column in df.columns]

    aliases = {
        "transactiondate": "Transaction Date",
        "transactiondatetime": "Transaction Date",
        "dateoftransaction": "Transaction Date",
        "transactiontimestamp": "Transaction Date",
        "transdate": "Transaction Date",
        "orderdate": "Transaction Date",
        "invoicedate": "Transaction Date",
        "datetime": "Transaction Date",
        "timestamp": "Transaction Date",
        "date": "Transaction Date",
        "totalspent": "Total Spent",
        "totalspend": "Total Spent",
        "totalamount": "Total Spent",
        "transactionamount": "Total Spent",
        "amountspent": "Total Spent",
        "amountpaid": "Total Spent",
        "salesamount": "Total Spent",
        "totalsales": "Total Spent",
        "ordertotal": "Total Spent",
        "grandtotal": "Total Spent",
        "totalrevenue": "Total Spent",
        "amount": "Total Spent",
        "revenue": "Total Spent",
        "sales": "Total Spent",
        "location": "Location",
        "storelocation": "Location",
        "branch": "Location",
        "paymentmethod": "Payment Method",
        "payment": "Payment Method",
        "customertype": "Customer Type",
        "customer": "Customer Type",
        "transactionid": "Transaction ID",
        "orderid": "Transaction ID",
    }

    rename_map = {}
    for column in df.columns:
        normalized = "".join(character for character in column.lower() if character.isalnum())
        canonical = aliases.get(normalized)
        if canonical and canonical not in df.columns:
            rename_map[column] = canonical
    df = df.rename(columns=rename_map)

    required = ["Transaction Date", "Total Spent"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        found_columns = ", ".join(repr(column) for column in df.columns)
        raise ValueError(
            "Could not identify required column(s): "
            + ", ".join(missing)
            + ". Columns detected in this CSV: "
            + (found_columns or "(none)")
        )

    df["Transaction Date"] = pd.to_datetime(
        df["Transaction Date"], errors="coerce", format="mixed"
    )
    df["Total Spent"] = pd.to_numeric(
        df["Total Spent"], errors="coerce"
    )

    for column in ("Location", "Payment Method", "Customer Type", "Transaction ID"):
        if column not in df.columns:
            df[column] = "Unknown" if column != "Transaction ID" else ""

    return df


@st.cache_data
def load_csv(path: str) -> pd.DataFrame:
    df = normalize_csv(pd.read_csv(path))

    for column in df.select_dtypes(include=["object", "string"]).columns:
        df[column] = df[column].replace(
            {"", " ", "UNKNOWN", "ERROR"}, pd.NA
        )

    quantity_columns = [
        column
        for column in df.columns
        if not column.startswith("Extra Column")
        and column not
        in {
            "Transaction ID",
            "Transaction Date",
            "Location",
            "Payment Method",
            "Customer Type",
            "Total Spent",
        }
    ]
    df[quantity_columns] = df[quantity_columns].apply(
        pd.to_numeric, errors="coerce"
    ).fillna(0)

    df = pd.concat(
        [
            df,
            pd.DataFrame(
                {
                    "Transaction Month": df["Transaction Date"]
                    .dt.to_period("M")
                    .astype("string"),
                    "Items Sold": df[quantity_columns].sum(axis=1),
                },
                index=df.index,
            ),
        ],
        axis=1,
    )
    return df


def prepare_csv(source) -> pd.DataFrame:
    df = normalize_csv(
        pd.read_csv(source, sep=None, engine="python", encoding="utf-8-sig")
    )
    for column in df.select_dtypes(include=["object", "string"]).columns:
        df[column] = df[column].replace({"", " ", "UNKNOWN", "ERROR"}, pd.NA)

    meta_columns = {
        "Transaction ID",
        "Transaction Date",
        "Location",
        "Payment Method",
        "Customer Type",
        "Total Spent",
        "Transaction Month",
        "Items Sold",
    }
    quantity_columns = [
        column
        for column in df.columns
        if not column.startswith("Extra Column") and column not in meta_columns
    ]
    df[quantity_columns] = df[quantity_columns].apply(
        pd.to_numeric, errors="coerce"
    ).fillna(0)
    df = pd.concat(
        [
            df,
            pd.DataFrame(
                {
                    "Transaction Month": df["Transaction Date"]
                    .dt.to_period("M")
                    .astype("string"),
                    "Items Sold": df[quantity_columns].sum(axis=1),
                },
                index=df.index,
            ),
        ],
        axis=1,
    )
    return df


def render_dataset_dashboard(df: pd.DataFrame, palette: list[str]) -> None:
    df = df.dropna(axis=1, how="all").copy()
    df.columns = [str(column).strip() for column in df.columns]
    normalized_columns = {
        "".join(character for character in column.upper() if character.isalnum())
        for column in df.columns
    }
    is_covid_dataset = (
        {"MEDICALUNIT", "PATIENTTYPE"}.issubset(normalized_columns)
        and bool(
            {"CLASSIFICATIONFINAL", "CLASIFFICATIONFINAL"} & normalized_columns
        )
    )

    st.title(
        "COVID-19 patient overview"
        if is_covid_dataset
        else "Dataset overview",
        icon=":material/analytics:",
        anchor=False,
    )
    st.caption(
        "Explore patient records, coded indicators, and data completeness."
        if is_covid_dataset
        else "Explore your uploaded data, distributions, and data completeness."
    )

    numeric_columns = df.select_dtypes(include="number").columns.tolist()
    age_column = next(
        (column for column in df.columns if column.strip().upper() == "AGE"),
        None,
    )
    age_values = (
        pd.to_numeric(df[age_column], errors="coerce").dropna()
        if age_column is not None
        else pd.Series(dtype="float64")
    )
    date_died_column = next(
        (column for column in df.columns if column.strip().upper() == "DATE_DIED"),
        None,
    )
    death_count = None
    if date_died_column is not None:
        death_values = df[date_died_column].astype("string").str.strip()
        death_count = int(
            pd.to_datetime(
                death_values.mask(death_values.str.upper().eq("9999-99-99")),
                errors="coerce",
            )
            .notna()
            .sum()
        )

    hospitalized_count = None
    patient_type = next(
        (column for column in df.columns if column.strip().upper() == "PATIENT_TYPE"),
        None,
    )
    if patient_type is not None:
        hospitalized_count = int(
            df[patient_type].astype("string").str.strip().eq("2").sum()
        )

    missing_percent = (
        df.isna().sum().sum() / (len(df) * len(df.columns)) * 100
        if len(df) and len(df.columns)
        else 0
    )

    with st.container(horizontal=True):
        with st.container(border=True, key="dataset_kpi_records"):
            st.metric(
                ":material/groups: Records",
                f"{len(df):,}",
                help="Number of rows in the uploaded dataset",
            )
        with st.container(border=True, key="dataset_kpi_fields"):
            st.metric(
                ":material/view_column: Fields",
                f"{len(df.columns):,}",
                help="Number of columns in the uploaded dataset",
            )
        if not age_values.empty:
            with st.container(border=True, key="dataset_kpi_age"):
                st.metric(
                    ":material/cake: Average age",
                    f"{age_values.mean():.1f}",
                    help="Mean of valid values in the AGE field",
                )
        if death_count is not None:
            with st.container(border=True, key="dataset_kpi_deaths"):
                st.metric(
                    ":material/monitor_heart: Recorded deaths",
                    f"{death_count:,}",
                    help="Rows with a recorded DATE_DIED value; 9999-99-99 is treated as no recorded death",
                )
        elif hospitalized_count is not None:
            with st.container(border=True, key="dataset_kpi_hospitalized"):
                st.metric(
                    ":material/local_hospital: Hospitalized",
                    f"{hospitalized_count:,}",
                    help="Rows where PATIENT_TYPE is coded as 2",
                )
        with st.container(border=True, key="dataset_kpi_missing"):
            st.metric(
                ":material/health_and_safety: Missing values",
                f"{missing_percent:.1f}%",
                help="Share of all dataset cells that are empty",
            )

    categorical_columns = [
        column
        for column in df.columns
        if column != date_died_column
        and (not pd.api.types.is_numeric_dtype(df[column]) or df[column].nunique() <= 20)
    ]
    if categorical_columns:
        category_column = st.selectbox(
            "Explore category distribution",
            categorical_columns,
            key="dataset_category_column",
        )
        category_counts = (
            df[category_column]
            .astype("string")
            .fillna("Missing")
            .value_counts()
            .head(15)
            .rename_axis("Category")
            .reset_index(name="Records")
            .sort_values("Records", ascending=True)
        )
    else:
        category_column = None
        category_counts = pd.DataFrame(columns=["Category", "Records"])

    chart_left, chart_right = st.columns(2)
    with chart_left:
        with st.container(border=True, key="dataset_category_card"):
            st.subheader(
                f"{category_column} distribution"
                if category_column
                else "Category distribution",
                icon=":material/bar_chart:",
            )
            if category_counts.empty:
                st.info("No categorical fields are available to chart.")
            else:
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                        "dataset": {"source": category_counts},
                        "xAxis": {"type": "value"},
                        "yAxis": {"type": "category"},
                        "series": [
                            {
                                "type": "bar",
                                "itemStyle": {"color": palette[0], "borderRadius": 6},
                                "encode": {"x": "Records", "y": "Category"},
                            }
                        ],
                    },
                    alt=f"Record counts for the most common values in {category_column}",
                    height=350,
                )

    with chart_right:
        with st.container(border=True, key="dataset_age_card"):
            st.subheader("Age distribution", icon=":material/monitoring:")
            if age_values.empty:
                st.info("No numeric AGE field is available in this dataset.")
            else:
                age_bins = pd.cut(age_values, bins=10)
                age_distribution = (
                    age_bins.value_counts()
                    .sort_index()
                    .rename_axis("Age range")
                    .reset_index(name="Records")
                )
                age_distribution["Age range"] = age_distribution[
                    "Age range"
                ].astype(str)
                st.echarts_chart(
                    {
                        "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                        "dataset": {"source": age_distribution},
                        "xAxis": {"type": "category"},
                        "yAxis": {"type": "value"},
                        "series": [
                            {
                                "type": "bar",
                                "itemStyle": {"color": palette[1], "borderRadius": 6},
                                "encode": {"x": "Age range", "y": "Records"},
                            }
                        ],
                    },
                    alt="Patient record counts grouped into age ranges",
                    height=350,
                )

    quality = pd.DataFrame(
        {
            "Field": df.columns,
            "Data type": [str(dtype) for dtype in df.dtypes],
            "Missing": [int(count) for count in df.isna().sum()],
            "Unique values": [int(df[column].nunique(dropna=True)) for column in df],
        }
    )
    with st.container(border=True, key="dataset_quality_card"):
        st.subheader("Data quality", icon=":material/fact_check:")
        st.dataframe(
            quality,
            hide_index=True,
            alt="Data types, missing-value counts, and unique values by field",
        )

    with st.container(border=True, key="dataset_preview_card"):
        st.subheader("Uploaded records", icon=":material/table_rows:")
        st.dataframe(
            df.head(1000),
            hide_index=True,
            alt="First 1000 rows of the uploaded dataset",
            height=360,
        )


with st.sidebar:
    st.markdown("## :material/bakery_dining: Crumb")
    st.caption("Bakery performance workspace")
    st.markdown(":green-badge[:material/check_circle: Data ready]")

    uploaded_file = st.file_uploader(
        "Data source :material/database:",
        type=["csv"],
        help="Upload a bakery transaction CSV.",
    )

    palette_name = st.segmented_control(
        "Accent palette",
        ["Berry", "Ocean", "Citrus"],
        default="Berry",
        selection_mode="single",
        key="accent",
        help="Change the dashboard chart palette.",
    )

palettes = {
    "Berry": ["#9F1239", "#DB2777", "#F59E0B", "#7C3AED", "#F97316"],
    "Ocean": ["#0369A1", "#0891B2", "#14B8A6", "#6366F1", "#22C55E"],
    "Citrus": ["#EA580C", "#F59E0B", "#84CC16", "#10B981", "#E11D48"],
}
accent_palette = palettes[palette_name]

hover_card_keys = [
    "dataset_kpi_records",
    "dataset_kpi_fields",
    "dataset_kpi_age",
    "dataset_kpi_deaths",
    "dataset_kpi_hospitalized",
    "dataset_kpi_missing",
    "dataset_category_card",
    "dataset_age_card",
    "dataset_quality_card",
    "dataset_preview_card",
    "bakery_kpi_transactions",
    "bakery_kpi_items",
    "bakery_kpi_revenue",
    "bakery_kpi_average",
    "bakery_kpi_locations",
    "bakery_location_card",
    "bakery_items_card",
    "bakery_trend_card",
    "bakery_table_card",
]
hover_selectors = ", ".join(f".st-key-{key}" for key in hover_card_keys)
st.html(
    f"""
    <style>
    {hover_selectors} {{
        transition: transform 180ms ease, box-shadow 180ms ease;
    }}
    @media (hover: hover) and (prefers-reduced-motion: no-preference) {{
        {hover_selectors}:hover,
        {hover_selectors}:focus-within {{
            transform: translateY(-4px);
            box-shadow: 0 10px 28px rgba(18, 24, 40, 0.12);
        }}
    }}
    </style>
    """
)

default_path = Path(__file__).with_name("bakery_transactions_complete.csv")
if uploaded_file is not None:
    try:
        df = prepare_csv(uploaded_file)
    except ValueError as error:
        if str(error).startswith("Could not identify required column(s):"):
            try:
                uploaded_file.seek(0)
                dataset_df = pd.read_csv(
                    uploaded_file,
                    sep=None,
                    engine="python",
                    encoding="utf-8-sig",
                )
            except (pd.errors.EmptyDataError, pd.errors.ParserError) as read_error:
                st.error(str(read_error), title="Unable to read uploaded CSV")
                st.stop()
            if dataset_df.empty or len(dataset_df.columns) == 0:
                st.error("The uploaded CSV contains no data.", title="Empty dataset")
                st.stop()
            render_dataset_dashboard(dataset_df, accent_palette)
            st.stop()

        st.error(str(error), title="Unable to read uploaded CSV")
        st.stop()
    except (pd.errors.EmptyDataError, pd.errors.ParserError) as error:
        st.error(str(error), title="Unable to read uploaded CSV")
        st.stop()
elif default_path.is_file():
    try:
        df = load_csv(str(default_path))
    except ValueError as error:
        st.error(str(error), title="Unable to read default CSV")
        st.stop()
else:
    st.error("No CSV file found.", title="Data source missing")
    st.stop()

locations = ["All"] + sorted(df["Location"].dropna().unique().tolist())
payments = ["All"] + sorted(df["Payment Method"].dropna().unique().tolist())
customers = ["All"] + sorted(df["Customer Type"].dropna().unique().tolist())

with st.sidebar:
    st.subheader("Filters", icon=":material/tune:")
    selected_location = st.selectbox("Location", locations, key="location_filter")
    selected_payment = st.selectbox("Payment method", payments, key="payment_filter")
    selected_customer = st.selectbox("Customer type", customers, key="customer_filter")

    valid_dates = df["Transaction Date"].dropna()
    if not valid_dates.empty:
        date_bounds = st.date_input(
            "Date range",
            value=(valid_dates.min().date(), valid_dates.max().date()),
            key="date_filter",
        )
    else:
        date_bounds = None

    def reset_filters() -> None:
        st.session_state.location_filter = "All"
        st.session_state.payment_filter = "All"
        st.session_state.customer_filter = "All"
        if not valid_dates.empty:
            st.session_state.date_filter = (
                valid_dates.min().date(),
                valid_dates.max().date(),
            )

    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        width="stretch",
        on_click=reset_filters,
    )

filtered_df = df.copy()
if selected_location != "All":
    filtered_df = filtered_df[filtered_df["Location"] == selected_location]
if selected_payment != "All":
    filtered_df = filtered_df[filtered_df["Payment Method"] == selected_payment]
if selected_customer != "All":
    filtered_df = filtered_df[filtered_df["Customer Type"] == selected_customer]
if isinstance(date_bounds, tuple) and len(date_bounds) == 2:
    start_date, end_date = date_bounds
    filtered_df = filtered_df[
        filtered_df["Transaction Date"].dt.date.between(start_date, end_date)
    ]

header = st.container(horizontal=True, vertical_alignment="bottom")
with header:
    with st.container(gap="small"):
        st.title("Bakery performance", icon=":material/insights:", anchor=False)
        st.caption("A live view of sales, demand, and transaction mix.")
    with st.container(horizontal=True, horizontal_alignment="right", width="content"):
        st.badge(
            f"{len(filtered_df):,} transactions",
            icon=":material/receipt_long:",
            color="red",
        )
        st.download_button(
            "Export filtered CSV",
            data=filtered_df.to_csv(index=False).encode("utf-8"),
            file_name="bakery_transactions_filtered.csv",
            mime="text/csv",
            icon=":material/download:",
            width="content",
        )

total_revenue = filtered_df["Total Spent"].sum(min_count=1)
average_order = filtered_df["Total Spent"].mean()
active_locations = filtered_df["Location"].dropna().nunique()
valid_transaction_dates = filtered_df["Transaction Date"].notna().sum()

revenue_trend = (
    filtered_df.dropna(subset=["Transaction Month"])
    .groupby("Transaction Month", as_index=False)["Total Spent"]
    .sum()
)
revenue_trend = revenue_trend.sort_values("Transaction Month")

with st.container(horizontal=True):
    with st.container(border=True, key="bakery_kpi_transactions"):
        st.metric(
            ":material/receipt_long: Transactions",
            f"{len(filtered_df):,}",
            chart_data=filtered_df["Items Sold"].tail(20).tolist(),
            chart_type="bar",
            help="Filtered transaction count",
        )
    with st.container(border=True, key="bakery_kpi_items"):
        st.metric(
            ":material/shopping_basket: Items sold",
            f"{filtered_df['Items Sold'].sum():,.0f}",
            chart_data=filtered_df["Items Sold"].tail(20).tolist(),
            chart_type="area",
            help="Sum of item quantities",
        )
    with st.container(border=True, key="bakery_kpi_revenue"):
        st.metric(
            ":material/payments: Total revenue",
            f"{total_revenue:,.0f}" if pd.notna(total_revenue) else "N/A",
            chart_data=revenue_trend["Total Spent"].tail(20).tolist(),
            chart_type="line",
            help="Total spend across filtered transactions",
        )
    with st.container(border=True, key="bakery_kpi_average"):
        st.metric(
            ":material/calculate: Average order",
            f"{average_order:,.2f}" if pd.notna(average_order) else "N/A",
            help="Average transaction spend",
        )
    with st.container(border=True, key="bakery_kpi_locations"):
        st.metric(
            ":material/storefront: Locations",
            f"{active_locations:,}",
            help="Locations represented in the current view",
        )

location_sales = (
    filtered_df.groupby("Location", dropna=True)["Total Spent"]
    .sum()
    .sort_values(ascending=False)
    .reset_index(name="Total Spent")
)

meta_columns = {
    "Transaction ID",
    "Transaction Date",
    "Location",
    "Payment Method",
    "Customer Type",
    "Total Spent",
    "Transaction Month",
    "Items Sold",
}
quantity_columns = [
    column
    for column in filtered_df.columns
    if not column.startswith("Extra Column") and column not in meta_columns
]
top_items = (
    filtered_df[quantity_columns].sum()
    .sort_values(ascending=False)
    .head(10)
    .rename_axis("Item")
    .reset_index(name="Quantity")
)

chart_left, chart_right = st.columns(2)
with chart_left:
    with st.container(border=True, key="bakery_location_card"):
        st.subheader("Revenue by location", icon=":material/location_on:")
        if location_sales.empty:
            st.info("No valid location revenue data.")
        else:
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                    "dataset": {"source": location_sales},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value"},
                    "series": [
                        {
                            "type": "bar",
                            "itemStyle": {
                                "borderRadius": 6,
                                "color": accent_palette[0],
                            },
                            "encode": {"x": "Location", "y": "Total Spent"},
                        }
                    ],
                },
                alt="Revenue by location, with the leading location highlighted by its sales rank",
                height=350,
            )

with chart_right:
    with st.container(border=True, key="bakery_items_card"):
        st.subheader("Top 10 items", icon=":material/trophy:")
        if top_items.empty:
            st.info("No item quantity data.")
        else:
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                    "dataset": {"source": top_items.sort_values("Quantity", ascending=True)},
                    "xAxis": {"type": "value"},
                    "yAxis": {"type": "category", "inverse": True},
                    "series": [
                        {
                            "type": "bar",
                            "itemStyle": {
                                "borderRadius": 6,
                                "color": accent_palette[1],
                            },
                            "encode": {"x": "Quantity", "y": "Item"},
                        }
                    ],
                },
                alt="Ten bakery items with the highest quantities sold",
                height=350,
            )

with st.container(border=True, key="bakery_trend_card"):
    st.subheader("Revenue trend", icon=":material/show_chart:")
    if revenue_trend.empty:
        st.info("No monthly revenue data.")
    else:
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "valueFormatter": "compact"},
                "dataset": {"source": revenue_trend},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value"},
                "series": [
                    {
                        "type": "line",
                        "smooth": True,
                        "showSymbol": True,
                        "lineStyle": {"width": 3, "color": accent_palette[2]},
                        "itemStyle": {"color": accent_palette[2]},
                        "areaStyle": {"opacity": 0.14, "color": accent_palette[2]},
                        "encode": {"x": "Transaction Month", "y": "Total Spent"},
                    }
                ],
            },
            alt="Monthly revenue trend for the filtered bakery transactions",
            height=280,
        )

with st.container(border=True, key="bakery_table_card"):
    header_left, header_right = st.columns([5, 1])
    with header_left:
        st.subheader("Transaction records", icon=":material/table_rows:")
    with header_right:
        st.caption(f"{len(filtered_df):,} rows")

    display_df = filtered_df.drop(
        columns=["Transaction Month", "Items Sold"], errors="ignore"
    )
    st.dataframe(
        display_df,
        hide_index=True,
        column_config={
            "Transaction Date": st.column_config.DateColumn(
                "Transaction Date",
                format="YYYY-MM-DD",
            ),
            "Total Spent": st.column_config.NumberColumn(
                "Total Spent",
                format="localized",
            ),
        },
        alt=f"{len(filtered_df):,} filtered bakery transaction records",
        height=360,
    )