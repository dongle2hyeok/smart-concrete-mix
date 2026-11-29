import streamlit as st
import pandas as pd
import numpy as np

from pathlib import Path
from io import BytesIO
from openpyxl.utils import column_index_from_string
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.dummy import DummyRegressor

st.set_page_config(
    page_title="SMART 콘크리트 배합설계",
    page_icon="🏗️",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background-color: #f4f7fb;
    color: #14243b;
}
[data-testid="stSidebar"] {
    background-color: #e8eef7;
}
[data-testid="stMetric"] {
    background-color: white;
    padding: 18px;
    border: 1px solid #dce4ee;
    border-radius: 14px;
}
.stButton button {
    background-color: #123c69;
    color: white;
    border-radius: 8px;
}
</style>
""", unsafe_allow_html=True)

st.title("🏗️ SMART 콘크리트 배합설계")
st.caption(
    "SMART CONCRETE MIX DESIGN SYSTEM 2.0"
    " | 국민대학교 토목공학 프로젝트"
)

# ---------------------------------
# 1. 참고 연구 데이터
# ---------------------------------

reference = pd.DataFrame({
    "호칭강도": [24, 27, 30, 35, 40, 45],
    "평균강도": [31.7, 35.4, 39.0, 44.8, 49.8, 55.5],
    "표준편차": [3.10, 3.48, 3.22, 3.82, 4.18, 4.65],
    "W/B": [0.50, 0.46, 0.44, 0.39, 0.35, 0.31]
})

grades = reference["호칭강도"].tolist()

water_ranges = {
    120: (165, 175),
    150: (170, 180),
    180: (173, 183),
    210: (175, 185)
}

# ---------------------------------
# 2. 설계 조건
# ---------------------------------

st.sidebar.header("설계 조건")

project = st.sidebar.text_input(
    "프로젝트명", "콘크리트 배합설계"
)

fc = st.sidebar.selectbox(
    "목표 호칭강도 (MPa)",
    [24, 27, 30, 33, 35, 40, 45],
    index=2
)

slump = st.sidebar.selectbox(
    "목표 슬럼프 (mm)",
    [120, 150, 180, 210],
    index=1
)

season = st.sidebar.selectbox(
    "시공 계절",
    ["표준기", "봄/가을", "여름", "겨울"]
)

correction = st.sidebar.number_input(
    "기온보정강도 (MPa)",
    min_value=0.0,
    value=0.0
)

default_sd = float(np.interp(
    fc, grades, reference["표준편차"]
))

sd = st.sidebar.number_input(
    "압축강도 표준편차 (MPa)",
    min_value=0.1,
    value=default_sd,
    key=f"sd_{fc}"
)

volume = st.sidebar.number_input(
    "총 생산량 (m³)",
    min_value=1.0,
    value=1000.0
)

durability = st.sidebar.slider(
    "내구성 최대 W/B (%)",
    30, 60, 50
) / 100

air = st.sidebar.slider(
    "목표 공기량 (%)",
    1.0, 7.0, 4.5, 0.5
)

slag_ratio = st.sidebar.slider(
    "고로슬래그 치환율 (%)",
    0, 40, 15
) / 100

fly_ratio = st.sidebar.slider(
    "플라이애시 치환율 (%)",
    0, 25, 15
) / 100

st.sidebar.caption(
    "기온보정강도 및 내구성 제한은 "
    "적용 시방서에 따라 입력하세요."
)

fcn = fc + correction

if fcn <= 35:
    target = max(
        fcn + 1.34 * sd,
        fcn - 3.5 + 2.33 * sd
    )
else:
    target = max(
        fcn + 1.34 * sd,
        0.9 * fcn + 2.33 * sd
    )

base_wb = float(np.interp(
    fc, grades, reference["W/B"]
))

wb = min(base_wb, durability)

water = float(np.mean(water_ranges[slump]))

# ---------------------------------
# 3. 재료 단가 및 배합 계산
# ---------------------------------

materials = [
    "시멘트", "고로슬래그", "플라이애시",
    "물", "잔골재", "굵은골재", "혼화제"
]

with st.sidebar.expander("재료 단가 설정 (원/kg)"):

    defaults = [120, 80, 60, 2, 25, 23, 1500]

    prices = {}

    for name, price in zip(materials, defaults):

        prices[name] = st.number_input(
            name,
            min_value=0.0,
            value=float(price),
            key="price_" + name
        )

def sand_ratio(r):

    if r < 0.35:
        return 0.46

    if r < 0.40:
        return 0.47

    if r < 0.45:
        return 0.49

    return 0.50

def calculate_mix(w, r):

    binder = w / r

    slag = binder * slag_ratio

    fly = binder * fly_ratio

    cement = binder - slag - fly

    admixture = binder * 0.008

    # 교육용 재료 밀도 가정 (kg/m³)

    used_volume = (
        cement / 3150
        + slag / 2900
        + fly / 2200
        + w / 1000
        + admixture / 1100
        + air / 100
    )

    remaining = 1 - used_volume

    if remaining <= 0:
        return None

    sa = sand_ratio(r)

    sand = remaining * sa * 2600

    gravel = remaining * (1 - sa) * 2650

    amounts = [
        cement, slag, fly, w,
        sand, gravel, admixture
    ]

    table = pd.DataFrame({
        "재료": materials,
        "배합량 (kg/m³)": amounts
    })

    table["재료비 (원/m³)"] = [
        a * prices[m]
        for m, a in zip(materials, amounts)
    ]

    return table

mix = calculate_mix(water, wb)

if mix is None:

    st.error("재료 체적 조건을 다시 확인하세요.")

    st.stop()

base_cost = float(
    mix["재료비 (원/m³)"].sum()
)

# ---------------------------------
# 4. 실제 엑셀 자동 인식
# ---------------------------------

column_map = {
    "공장그룹": "A",
    "호칭강도": "E",
    "배합강도": "F",
    "목표슬럼프": "G",
    "목표공기량": "H",
    "최대골재치수": "I",
    "고로슬래그율": "J",
    "플라이애시율": "K",
    "W/B": "M",
    "S/a": "N",
    "물": "O",
    "회수수": "P",
    "시멘트1": "Q",
    "시멘트2": "R",
    "실측슬럼프": "CY",
    "28일압축강도": "DF"
}

features = [
    "호칭강도",
    "배합강도",
    "목표슬럼프",
    "목표공기량",
    "최대골재치수",
    "W/B",
    "S/a"
]

@st.cache_data(show_spinner=False)
def load_data(file_bytes, strength_col="DF", slump_col="CY"):

    raw = pd.read_excel(
        BytesIO(file_bytes),
        sheet_name="배합 정보",
        header=None,
        engine="openpyxl"
    )

    # 엑셀 1~5행은 제목, 6행부터 데이터

    raw = raw.iloc[5:].copy()

    mapping = column_map.copy()

    mapping["28일압축강도"] = strength_col

    mapping["실측슬럼프"] = slump_col

    result = {}

    for name, letter in mapping.items():

        idx = column_index_from_string(letter) - 1

        if idx >= raw.shape[1]:

            raise ValueError(
                f"{letter}열을 찾을 수 없습니다."
            )

        result[name] = raw.iloc[:, idx]

    df = pd.DataFrame(result)

    # 병합된 그룹 식별 번호 채우기

    df["공장그룹"] = pd.to_numeric(
        df["공장그룹"],
        errors="coerce"
    ).ffill()

    for name in df.columns:

        if name != "공장그룹":

            df[name] = pd.to_numeric(
                df[name],
                errors="coerce"
            )

    for name in ["W/B", "S/a"]:

        df.loc[
            df[name].between(0.01, 1.0),
            name
        ] *= 100

    df = df[
        df["호칭강도"].between(15, 100)
    ].copy()

    df = df.replace(
        [np.inf, -np.inf],
        np.nan
    )

    return df.reset_index(drop=True)

# ---------------------------------
# 5. AI 학습 및 공장 그룹 검증
# ---------------------------------

def train_model(df, target_name):

    data = df[
        features + [target_name, "공장그룹"]
    ].dropna().copy()

    if target_name == "28일압축강도":

        data = data[
            data[target_name].between(1, 150)
        ]

    else:

        data = data[
            data[target_name].between(1, 300)
        ]

    if len(data) < 40:

        return None, "유효 시험 데이터 부족"

    if data["공장그룹"].nunique() < 5:

        return None, "검증용 공장 그룹 부족"

    X = data[features]

    y = data[target_name]

    split = GroupShuffleSplit(
        n_splits=1,
        test_size=0.2,
        random_state=42
    )

    tr, te = next(
        split.split(
            X,
            y,
            groups=data["공장그룹"]
        )
    )

    model = RandomForestRegressor(
        n_estimators=200,
        max_depth=12,
        min_samples_leaf=4,
        random_state=42,
        n_jobs=-1
    )

    model.fit(
        X.iloc[tr],
        y.iloc[tr]
    )

    predicted = model.predict(
        X.iloc[te]
    )

    baseline = DummyRegressor(
        strategy="mean"
    )

    baseline.fit(
        X.iloc[tr],
        y.iloc[tr]
    )

    baseline_pred = baseline.predict(
        X.iloc[te]
    )

    residual = (
        y.iloc[te].to_numpy()
        - predicted
    )

    result = {

        "model": model,

        "count": len(data),

        "train_count": len(tr),

        "test_count": len(te),

        "MAE": mean_absolute_error(
            y.iloc[te],
            predicted
        ),

        "RMSE": np.sqrt(
            mean_squared_error(
                y.iloc[te],
                predicted
            )
        ),

        "R2": r2_score(
            y.iloc[te],
            predicted
        ),

        "baseline_MAE": mean_absolute_error(
            y.iloc[te],
            baseline_pred
        ),

        "q05": float(
            np.quantile(residual, 0.05)
        ),

        "q95": float(
            np.quantile(residual, 0.95)
        ),

        "ranges": {

            f: (
                float(X.iloc[tr][f].min()),
                float(X.iloc[tr][f].max())
            )

            for f in features

        },

        "plot": pd.DataFrame({

            "실측값": y.iloc[te].to_numpy(),

            "예측값": predicted

        }),

        "importance": pd.DataFrame({

            "변수": features,

            "중요도": model.feature_importances_

        }).sort_values(
            "중요도",
            ascending=False
        )

    }

    return result, None

# ---------------------------------
# 6. 엑셀 자동 연결 및 AI 자동 학습
# ---------------------------------

@st.cache_resource(show_spinner=False)
def train_auto_models(file_bytes):

    data = load_data(
        file_bytes,
        "DF",
        "CY"
    )

    trained_models = {}

    errors = []

    for name in [
        "28일압축강도",
        "실측슬럼프"
    ]:

        result, error = train_model(
            data,
            name
        )

        if result is not None:

            trained_models[name] = result

        else:

            errors.append(
                f"{name}: {error}"
            )

    return trained_models, errors

df = None

models = {}

# GitHub에 저장된 엑셀 자동 탐색

data_path = Path(__file__).resolve().parent / "concrete_data.xlsx"

with st.expander(
    "📂 AI 학습 데이터 자동 연결",
    expanded=True
):

    if data_path.exists():

        try:

            file_bytes = data_path.read_bytes()

            df = load_data(
                file_bytes,
                "DF",
                "CY"
            )

            st.success(
                "✅ 엑셀 데이터 자동 연결 완료"
            )

            st.caption(
                "내장 데이터: concrete_data.xlsx"
            )

            a, b, c = st.columns(3)

            a.metric(
                "배합 데이터",
                f"{len(df):,}건"
            )

            b.metric(
                "압축강도 기록",
                f'{df["28일압축강도"].count():,}건'
            )

            c.metric(
                "슬럼프 기록",
                f'{df["실측슬럼프"].count():,}건'
            )

            with st.spinner(
                "AI 자동 학습 및 검증 중..."
            ):

                models, errors = train_auto_models(
                    file_bytes
                )

            for error in errors:

                st.warning(error)

            if "28일압축강도" in models:

                st.success(
                    "✅ 압축강도 AI 학습 완료"
                )

            if "실측슬럼프" in models:

                st.success(
                    "✅ 슬럼프 AI 학습 완료"
                )

            if len(models) == 2:

                st.success(
                    "🚀 AI 자동 학습 및 검증 완료"
                )

                st.info(
                    "엑셀 업로드 없이 바로 "
                    "배합설계 및 AI 예측을 "
                    "이용할 수 있습니다."
                )

            st.caption(
                "표시된 기록 수는 최종 유효 "
                "학습 데이터 수와 다를 수 있습니다."
            )

            st.caption(
                "DF·CY 시험 결과 열과 A열 그룹 "
                "식별 체계는 원본 확인이 필요합니다."
            )

        except Exception as e:

            st.error(
                f"데이터 자동 연결 오류: {e}"
            )

    else:

        st.error(
            "concrete_data.xlsx 파일이 없습니다."
        )

        st.info(
            "GitHub 저장소에서 app.py와 같은 "
            "폴더에 concrete_data.xlsx 파일이 "
            "있는지 확인하세요."
        )

st.session_state["models"] = models

# ---------------------------------
# 7. AI 배합 예측
# ---------------------------------

def predict(name, r):

    if name not in models:

        return None

    info = models[name]

    row = pd.DataFrame([{

        "호칭강도": fc,

        "배합강도": target,

        "목표슬럼프": slump,

        "목표공기량": air,

        "최대골재치수": 25,

        "W/B": r * 100,

        "S/a": sand_ratio(r) * 100

    }], columns=features)

    for f in features:

        low, high = info["ranges"][f]

        if not low <= row.iloc[0][f] <= high:

            return None

    estimate = float(
        info["model"].predict(row)[0]
    )

    return (

        estimate,

        estimate + info["q05"],

        estimate + info["q95"]

    )

# ---------------------------------
# 8. 메인 대시보드
# ---------------------------------

a, b, c, d = st.columns(4)

a.metric(
    "목표 호칭강도",
    f"{fc} MPa"
)

b.metric(
    "목표 배합강도",
    f"{target:.2f} MPa"
)

c.metric(
    "목표 슬럼프",
    f"{slump} mm"
)

d.metric(
    "참고 연구 데이터",
    "4,169건"
)

tabs = st.tabs([

    "배합설계",

    "자동 최적화",

    "경제성",

    "데이터 분석",

    "AI 학습",

    "품질관리",

    "결과보고서"

])

# ---------------------------------
# TAB 1. 배합설계
# ---------------------------------

with tabs[0]:

    st.header("01. 콘크리트 배합설계")

    a, b, c = st.columns(3)

    a.metric(
        "초기 W/B",
        f"{wb*100:.1f}%"
    )

    b.metric(
        "단위수량",
        f"{water:.1f} kg/m³"
    )

    c.metric(
        "잔골재율",
        f"{sand_ratio(wb)*100:.1f}%"
    )

    st.subheader("1m³ 기준 초기 배합표")

    st.dataframe(
        mix.round(2),
        hide_index=True
    )

    chart = mix[
        ["재료", "배합량 (kg/m³)"]
    ].copy()

    st.bar_chart(
        chart,
        x="재료",
        y="배합량 (kg/m³)"
    )

    strength = predict(
        "28일압축강도",
        wb
    )

    slump_pred = predict(
        "실측슬럼프",
        wb
    )

    a, b = st.columns(2)

    if strength is not None:

        a.metric(
            "AI 압축강도 예측",
            f"{strength[0]:.2f} MPa"
        )

        a.caption(
            f"경험적 오차 범위: "
            f"{strength[1]:.2f} ~ "
            f"{strength[2]:.2f} MPa"
        )

    else:

        a.info(
            "강도 예측 모델 미학습 "
            "또는 학습 범위 초과"
        )

    if slump_pred is not None:

        b.metric(
            "AI 슬럼프 예측",
            f"{slump_pred[0]:.1f} mm"
        )

        b.caption(
            f"경험적 오차 범위: "
            f"{slump_pred[1]:.1f} ~ "
            f"{slump_pred[2]:.1f} mm"
        )

    else:

        b.info(
            "슬럼프 예측 모델 미학습 "
            "또는 학습 범위 초과"
        )

    st.caption(
        "경험적 오차 범위는 검증 데이터의 "
        "잔차 분위수이며 성능을 보장하지 않습니다."
    )

    st.warning(
        "초기 배합은 시험배합 검토용입니다. "
        "AI 예측은 현장 시험을 대체하지 않습니다."
    )

# ---------------------------------
# TAB 2. 자동 최적화
# ---------------------------------

candidates = []

for r in np.arange(
    0.30,
    min(wb, durability) + 0.0001,
    0.01
):

    r = round(float(r), 3)

    for w in range(

        water_ranges[slump][0],

        water_ranges[slump][1] + 1,

        2

    ):

        table = calculate_mix(w, r)

        if table is None:

            continue

        cost = float(
            table["재료비 (원/m³)"].sum()
        )

        candidates.append({

            "W/B (%)": r * 100,

            "단위수량": w,

            "결합재량": w / r,

            "재료비 (원/m³)": cost,

            "기준 배합 대비 절감률 (%)":

                (base_cost - cost)
                / base_cost * 100

                if base_cost > 0 else 0

        })

candidate_df = pd.DataFrame(candidates)

with tabs[1]:

    st.header("02. 경제적 배합 후보 탐색")

    if candidate_df.empty:

        st.warning(
            "설계 조건에 맞는 후보가 없습니다."
        )

    else:

        ordered = candidate_df.sort_values(
            "재료비 (원/m³)"
        ).reset_index(drop=True)

        st.metric(
            "탐색 후보 수",
            len(ordered)
        )

        st.dataframe(
            ordered.head(15).round(2),
            hide_index=True
        )

        st.download_button(

            "배합 후보 CSV 다운로드",

            ordered.to_csv(
                index=False
            ).encode("utf-8-sig"),

            file_name="mix_candidates.csv",

            mime="text/csv"

        )

    st.info(
        "현재 후보는 참고 W/B 및 단위수량 조건과 "
        "재료비를 기준으로 탐색합니다. "
        "AI 모델에 실제 단위수량과 재료량이 "
        "포함되지 않아 AI 성능 보장 최적화는 아닙니다."
    )

# ---------------------------------
# TAB 3. 경제성
# ---------------------------------

with tabs[2]:

    st.header("03. 경제성 분석")

    a, b = st.columns(2)

    a.metric(
        "초기 재료비",
        f"{base_cost:,.0f} 원/m³"
    )

    b.metric(
        "전체 예상 재료비",
        f"{base_cost*volume:,.0f} 원"
    )

    st.bar_chart(

        mix[["재료", "재료비 (원/m³)"]],

        x="재료",

        y="재료비 (원/m³)"

    )

    if not candidate_df.empty:

        cheapest = float(
            candidate_df["재료비 (원/m³)"].min()
        )

        saving = (
            base_cost - cheapest
        ) * volume

        st.metric(
            "최저가 후보 대비 차액",
            f"{saving:,.0f} 원"
        )

    st.caption(
        "단가는 수정 가능한 가정값입니다. "
        "운반비, 인건비, 시험비는 포함하지 않습니다."
    )

# ---------------------------------
# TAB 4. 데이터 분석
# ---------------------------------

with tabs[3]:

    st.header("04. 연구 데이터 분석")

    st.caption(
        "2020~2026년 참고 연구보고서 요약값"
    )

    st.dataframe(
        reference,
        hide_index=True
    )

    st.line_chart(

        reference,

        x="호칭강도",

        y="평균강도"

    )

    st.line_chart(

        reference,

        x="호칭강도",

        y="W/B"

    )

    if df is not None:

        st.subheader(
            "자동 연결 데이터 실측 통계"
        )

        measured = df.groupby(
            "호칭강도"
        )["28일압축강도"].agg(

            ["count", "mean", "std"]

        )

        st.dataframe(
            measured.round(3)
        )

        st.subheader(
            "호칭강도별 평균 실측 압축강도"
        )

        strength_chart = measured.reset_index()

        st.bar_chart(

            strength_chart,

            x="호칭강도",

            y="mean"

        )

        st.subheader(
            "목표 슬럼프별 평균 실측 슬럼프"
        )

        slump_chart = df.groupby(

            "목표슬럼프"

        )["실측슬럼프"].mean().reset_index()

        st.bar_chart(

            slump_chart,

            x="목표슬럼프",

            y="실측슬럼프"

        )

# ---------------------------------
# TAB 5. AI 학습 결과
# ---------------------------------

with tabs[4]:

    st.header("05. AI 모델 학습 및 검증")

    if not models:

        st.info(
            "상단 AI 데이터 자동 연결 상태를 "
            "확인하세요."
        )

    for name, result in models.items():

        with st.container(border=True):

            st.subheader(name)

            a, b, c, d = st.columns(4)

            a.metric(
                "유효 데이터",
                result["count"]
            )

            b.metric(
                "MAE",
                f'{result["MAE"]:.3f}'
            )

            c.metric(
                "RMSE",
                f'{result["RMSE"]:.3f}'
            )

            d.metric(
                "R²",
                f'{result["R2"]:.3f}'
            )

            st.write(

                "학습 데이터:",

                result["train_count"],

                "| 검증 데이터:",

                result["test_count"]

            )

            st.write(

                "단순 평균 모델 MAE:",

                round(result["baseline_MAE"], 3)

            )

            baseline_mae = result["baseline_MAE"]

            if baseline_mae > 0:

                improvement = (

                    1 - result["MAE"] / baseline_mae

                ) * 100

                st.metric(

                    "기준 모델 대비 MAE 개선율",

                    f"{improvement:.1f}%"

                )

            st.subheader("실측값과 AI 예측값 비교")

            st.scatter_chart(

                result["plot"],

                x="실측값",

                y="예측값"

            )

            st.subheader("AI 변수 중요도")

            st.bar_chart(

                result["importance"],

                x="변수",

                y="중요도"

            )

    st.caption(
        "파일 번호를 공장 그룹으로 가정한 "
        "그룹 분리 검증입니다. "
        "실제 식별 체계를 확인해야 합니다."
    )

    st.caption(
        "MAE와 RMSE의 단위는 압축강도 MPa, "
        "슬럼프 mm입니다."
    )

# ---------------------------------
# TAB 6. 품질관리
# ---------------------------------

with tabs[5]:

    st.header("06. 시험배합 및 품질관리")

    st.subheader("골재 함수율 보정")

    sand_moisture = st.number_input(

        "잔골재 총 함수율 (%)",

        0.0, 20.0, 4.0

    ) / 100

    sand_absorption = st.number_input(

        "잔골재 흡수율 (%)",

        0.0, 10.0, 1.0

    ) / 100

    gravel_moisture = st.number_input(

        "굵은골재 총 함수율 (%)",

        0.0, 20.0, 1.0

    ) / 100

    gravel_absorption = st.number_input(

        "굵은골재 흡수율 (%)",

        0.0, 10.0, 0.5

    ) / 100

    sand_ssd = float(

        mix.loc[

            mix["재료"] == "잔골재",

            "배합량 (kg/m³)"

        ].iloc[0]

    )

    gravel_ssd = float(

        mix.loc[

            mix["재료"] == "굵은골재",

            "배합량 (kg/m³)"

        ].iloc[0]

    )

    sand_dry = sand_ssd / (
        1 + sand_absorption
    )

    gravel_dry = gravel_ssd / (
        1 + gravel_absorption
    )

    corrected_sand = sand_dry * (
        1 + sand_moisture
    )

    corrected_gravel = gravel_dry * (
        1 + gravel_moisture
    )

    corrected_water = (

        water

        - sand_dry * (
            sand_moisture - sand_absorption
        )

        - gravel_dry * (
            gravel_moisture - gravel_absorption
        )

    )

    a, b, c = st.columns(3)

    a.metric(

        "보정 투입수량",

        f"{corrected_water:.2f} kg/m³"

    )

    b.metric(

        "보정 잔골재량",

        f"{corrected_sand:.2f} kg/m³"

    )

    c.metric(

        "보정 굵은골재량",

        f"{corrected_gravel:.2f} kg/m³"

    )

    if corrected_water < 0:

        st.error(
            "함수율 및 재료 조건을 재검토하세요."
        )

    st.subheader("현장 확인 체크리스트")

    checks = [

        "적용 시방서 및 내구성 기준 확인",

        "재료 밀도 및 흡수율 확인",

        "골재 함수율 측정",

        "시험배합 실시",

        "실측 슬럼프 및 공기량 확인",

        "28일 압축강도 시험",

        "품질관리 담당자 검토"

    ]

    completed = sum(

        st.checkbox(
            item,
            key=f"qc_{i}"
        )

        for i, item in enumerate(checks)

    )

    st.progress(
        completed / len(checks)
    )

    st.write(
        f"확인 완료: {completed}/{len(checks)}"
    )

    if completed == len(checks):

        st.success(
            "품질관리 체크리스트 확인 완료"
        )

# ---------------------------------
# TAB 7. 결과 다운로드
# ---------------------------------

with tabs[6]:

    st.header("07. 배합설계 결과보고서")

    summary = pd.DataFrame({

        "항목": [

            "프로젝트명",

            "호칭강도 (MPa)",

            "목표 배합강도 (MPa)",

            "목표 슬럼프 (mm)",

            "시공 계절",

            "물-결합재비 (%)",

            "생산량 (m³)",

            "예상 재료비 (원/m³)",

            "전체 재료비 (원)",

            "AI 압축강도 예측 (MPa)",

            "AI 슬럼프 예측 (mm)"

        ],

        "결과": [

            project,

            fc,

            round(target, 3),

            slump,

            season,

            round(wb * 100, 2),

            volume,

            round(base_cost),

            round(base_cost * volume),

            round(strength[0], 3)
            if strength is not None
            else "예측 불가",

            round(slump_pred[0], 3)
            if slump_pred is not None
            else "예측 불가"

        ]

    })

    st.dataframe(

        summary.astype(str),

        hide_index=True

    )

    output = BytesIO()

    with pd.ExcelWriter(

        output,

        engine="openpyxl"

    ) as writer:

        summary.to_excel(

            writer,

            sheet_name="설계요약",

            index=False

        )

        mix.to_excel(

            writer,

            sheet_name="배합표",

            index=False

        )

        reference.to_excel(

            writer,

            sheet_name="참고연구데이터",

            index=False

        )

        candidate_df.to_excel(

            writer,

            sheet_name="경제적배합후보",

            index=False

        )

        for name, info in models.items():

            pd.DataFrame([{

                k: info[k]

                for k in [

                    "count",

                    "MAE",

                    "RMSE",

                    "R2",

                    "baseline_MAE"

                ]

            }]).to_excel(

                writer,

                sheet_name=name,

                index=False

            )

    st.download_button(

        "📥 최종 배합설계 결과 엑셀 다운로드",

        data=output.getvalue(),

        file_name="SMART_콘크리트_배합설계.xlsx",

        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    )

    st.info(
        "본 프로그램은 대학 연구 및 "
        "시험배합 검토용입니다."
    )

st.divider()

st.caption(
    "SMART CONCRETE MIX DESIGN 2.0"
    " | 국민대학교 토목공학 프로젝트"
)
