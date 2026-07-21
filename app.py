from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


APP_DIR = Path(__file__).resolve().parent
DATA_PATH = APP_DIR / "restaurants_processed.csv"
ORIGIN_LAT = 36.5544037
ORIGIN_LON = 136.6716932
DISTANCE_BAND_ORDER = ["5分以内", "6-10分", "11-15分", "16-20分", "20分超"]


st.set_page_config(
    page_title="小立野 徒歩圏グルメマップ",
    page_icon="🍽️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {max-width: 1240px; padding-top: 1.6rem; padding-bottom: 2.5rem;}
    h1, h2, h3 {letter-spacing: 0;}
    [data-testid="stMetric"] {border-top: 3px solid #187760; padding-top: 0.7rem;}
    [data-testid="stSidebar"] {border-right: 1px solid #d8dee4;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_data() -> pd.DataFrame:
    frame = pd.read_csv(DATA_PATH)
    frame["has_opening_hours"] = frame["has_opening_hours"].astype(bool)
    return frame


data = load_data()

st.title("小立野バス停から歩ける飲食店")
st.caption("小立野バス停2地点の中点を起点に、徒歩圏内の飲食店を比較")

with st.sidebar:
    st.header("絞り込み")
    max_minutes = st.slider(
        "推定徒歩時間（分）",
        min_value=3,
        max_value=25,
        value=15,
        step=1,
    )
    selected_categories = st.multiselect(
        "施設区分",
        options=sorted(data["category"].dropna().unique()),
        default=sorted(data["category"].dropna().unique()),
    )
    cuisine_options = sorted(
        value for value in data["cuisine_label"].dropna().unique() if value != "未登録"
    )
    selected_cuisines = st.multiselect("料理ジャンル", options=cuisine_options)
    opening_hours_only = st.toggle("営業時間情報あり", value=False)
    keyword = st.text_input("店名検索", placeholder="例：カフェ")

filtered = data[
    (data["estimated_walk_minutes"] <= max_minutes)
    & (data["category"].isin(selected_categories))
].copy()

if selected_cuisines:
    filtered = filtered[filtered["cuisine_label"].isin(selected_cuisines)]
if opening_hours_only:
    filtered = filtered[filtered["has_opening_hours"]]
if keyword.strip():
    filtered = filtered[
        filtered["name"].str.contains(keyword.strip(), case=False, na=False)
    ]

if filtered.empty:
    st.warning("条件に合う飲食店がありません。絞り込み条件を変更してください。")
    st.stop()

nearest = filtered.loc[filtered["estimated_walk_minutes"].idxmin()]
hours_coverage = filtered["has_opening_hours"].mean() * 100
metric_columns = st.columns(4)
metric_columns[0].metric("表示店舗数", f"{len(filtered)}店")
metric_columns[1].metric("最短推定徒歩", f"{nearest['estimated_walk_minutes']:.1f}分")
metric_columns[2].metric("平均推定徒歩", f"{filtered['estimated_walk_minutes'].mean():.1f}分")
metric_columns[3].metric("営業時間情報率", f"{hours_coverage:.0f}%")

st.subheader("店舗マップ")
map_data = filtered.copy()
map_data["marker_size"] = 13
map_figure = px.scatter_map(
    map_data,
    lat="latitude",
    lon="longitude",
    color="category",
    size="marker_size",
    size_max=14,
    hover_name="name",
    hover_data={
        "category": True,
        "cuisine_label": True,
        "estimated_walk_minutes": ":.1f",
        "marker_size": False,
        "latitude": False,
        "longitude": False,
    },
    color_discrete_sequence=["#187760", "#d9553f", "#2f6f9f", "#d9a31a"],
    zoom=13.2,
    center={"lat": ORIGIN_LAT, "lon": ORIGIN_LON},
    map_style="open-street-map",
    labels={
        "category": "施設区分",
        "cuisine_label": "料理ジャンル",
        "estimated_walk_minutes": "推定徒歩（分）",
    },
)
map_figure.add_scattermap(
    lat=[ORIGIN_LAT],
    lon=[ORIGIN_LON],
    mode="markers",
    marker={"size": 17, "color": "#111111"},
    text=["小立野バス停（2地点の中点）"],
    hoverinfo="text",
    name="起点",
)
map_figure.update_layout(
    height=510,
    margin={"l": 0, "r": 0, "t": 10, "b": 0},
    legend={"orientation": "h", "yanchor": "bottom", "y": 1.01},
)
st.plotly_chart(map_figure, width="stretch")

chart_left, chart_right = st.columns([1.15, 0.85])

with chart_left:
    st.subheader("近い店舗")
    ranking = filtered.nsmallest(12, "estimated_walk_minutes").sort_values(
        "estimated_walk_minutes", ascending=True
    )
    ranking_figure = px.bar(
        ranking,
        x="estimated_walk_minutes",
        y="name",
        color="category",
        orientation="h",
        color_discrete_sequence=["#187760", "#d9553f", "#2f6f9f", "#d9a31a"],
        labels={
            "estimated_walk_minutes": "推定徒歩時間（分）",
            "name": "店舗",
            "category": "施設区分",
        },
    )
    ranking_figure.update_layout(
        height=440,
        margin={"l": 0, "r": 10, "t": 10, "b": 0},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.01},
        yaxis={"categoryorder": "total descending"},
    )
    st.plotly_chart(ranking_figure, width="stretch")

with chart_right:
    st.subheader("徒歩時間帯の分布")
    band_counts = (
        filtered.assign(
            distance_band=pd.Categorical(
                filtered["distance_band"],
                categories=DISTANCE_BAND_ORDER,
                ordered=True,
            )
        )
        .groupby("distance_band", observed=False)
        .size()
        .reset_index(name="店舗数")
    )
    band_figure = px.bar(
        band_counts,
        x="distance_band",
        y="店舗数",
        color="店舗数",
        color_continuous_scale=["#d6eee6", "#187760"],
        labels={"distance_band": "推定徒歩時間帯"},
    )
    band_figure.update_layout(
        height=440,
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        coloraxis_showscale=False,
    )
    st.plotly_chart(band_figure, width="stretch")

st.subheader("店舗一覧")
display_data = filtered.sort_values("estimated_walk_minutes").rename(
    columns={
        "name": "店舗名",
        "category": "施設区分",
        "cuisine_label": "料理ジャンル",
        "estimated_walk_minutes": "推定徒歩（分）",
        "estimated_walk_distance_m": "推定徒歩距離（m）",
        "opening_hours": "営業時間",
        "website": "公式サイト",
        "osm_url": "地図",
    }
)
display_data[["料理ジャンル", "営業時間"]] = display_data[
    ["料理ジャンル", "営業時間"]
].fillna("—")
st.dataframe(
    display_data[
        [
            "店舗名",
            "施設区分",
            "料理ジャンル",
            "推定徒歩（分）",
            "推定徒歩距離（m）",
            "営業時間",
            "公式サイト",
            "地図",
        ]
    ],
    hide_index=True,
    width="stretch",
    column_config={
        "公式サイト": st.column_config.LinkColumn("公式サイト", display_text="開く"),
        "地図": st.column_config.LinkColumn("地図", display_text="OSM"),
        "推定徒歩（分）": st.column_config.NumberColumn(format="%.1f"),
        "推定徒歩距離（m）": st.column_config.NumberColumn(format="%d"),
    },
)

st.caption(
    "推定徒歩距離＝直線距離×1.25、推定徒歩時間＝推定徒歩距離÷80m/分。"
    "道路経路・信号・坂道は反映していません。"
)
st.caption(
    "Data © OpenStreetMap contributors / ODbL 1.0 | "
    "取得範囲：小立野バス停の中点から半径1.5km"
)
