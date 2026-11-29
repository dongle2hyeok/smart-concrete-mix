import streamlit as st
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import mean_absolute_error
from sklearn.metrics import mean_squared_error, r2_score

st.set_page_config(
    page_title="SMART 콘크리트 배합설계",
    page_icon="🏗️",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background-color: #f3f6fa;
    color: #172b42;
}
[data-testid="stSidebar"] {
    background-color: #e4ebf3;
}
[data-testid="stMetric"] {
    background: white;
    padding: 20px;
    border: 1px solid #dce4ee;
    border-radius: 14px;
}
.stButton > button {
    background: #173d60;
    color: white;
    border-radius: 9px;
    width: 100%;
}
</style>
""", unsafe_allow_html=True)

st.title("🏗️ SMART 콘크리트 배합설계")
st.caption(
    "SMART CONCRETE MIX DESIGN SYSTEM | "
    "국민대학교 토목공학 프로젝트"
)

REF = {
    24: [50, 3.10, 50, 31.7],
    27: [46, 3.48, 50, 35.4],
    30: [44, 3.22, 49, 39.0],
    35: [39, 3.82, 47, 44.8],
    40: [35, 4.18, 47, 49.8],
    45: [31, 4.65, 46, 55.5]
}

RANGES = {
    120: (165, 175),
    150: (170, 180),
    180: (173, 183),
    210: (175, 185)
}

names = [
    "시멘트", "혼화재", "물",
    "잔골재", "굵은골재", "혼화제"
]

a, b, c = st.columns(3)
a.metric("참고 연구 데이터", "4,169건")
b.metric("연구 기간", "2020~2026")
c.metric("시스템 버전", "V3.0")

st.sidebar.title("설계 조건")

project = st.sidebar.text_input(
    "프로젝트명", "콘크리트 배합설계"
)

f = st.sidebar.selectbox(
    "목표 호칭강도 (MPa)",
    list(REF), index=2
)

slump = st.sidebar.selectbox(
    "목표 슬럼프 (mm)",
    list(RANGES), index=1
)

season = st.sidebar.selectbox(
    "시공 계절", ["표준기", "여름", "겨울"]
)

correction = st.sidebar.number_input(
    "기온보정강도 (MPa)",
    min_value=0.0, value=0.0
)

sd = st.sidebar.number_input(
    "압축강도 표준편차 (MPa)",
    min_value=0.1,
    value=float(REF[f][1]),
    key=f"sd_{f}"
)

quantity = st.sidebar.number_input(
    "총 생산량 (m³)",
    min_value=1.0, value=1000.0
)

cap = st.sidebar.slider(
    "내구성 최대 W/B (%)",
    25, 60, 50
)

st.sidebar.caption(
    "내구성 제한 및 기온보정강도는 "
    "적용 시방서에 따라 입력하세요."
)

fn = f + correction

fcr = max(
    fn + 1.34 * sd,
    (fn - 3.5 if fn <= 35 else 0.9 * fn)
    + 2.33 * sd
)

tabs = st.tabs([
    "배합설계", "자동 최적화", "경제성",
    "데이터 분석", "AI 학습",
    "품질관리", "결과보고서"
])

with tabs[0]:
    st.header("01. 상세 배합설계")

    c1, c2 = st.columns(2)

    low, high = RANGES[slump]

    with c1:
        water = st.slider(
            "단위수량 (kg/m³)",
            150, 185,
            int((low + high) / 2),
            key=f"water_{slump}"
        )

        wb = st.slider(
            "물-결합재비 (%)",
            25, 60, REF[f][0],
            key=f"wb_{f}"
        )

        sand = st.slider(
            "잔골재율 (%)",
            40, 55, REF[f][2],
            key=f"sand_{f}"
        )

    with c2:
        replacement = st.slider(
            "혼화재 치환율 (%)", 0, 50, 20
        )

        air = st.slider(
            "목표 공기량 (%)", 3.0, 6.0, 4.5
        )

        admixture = st.slider(
            "혼화제 사용률 (%)",
            0.0, 2.0, 0.8, 0.1
        )

    with st.expander("재료 밀도 설정 (kg/m³)"):
        defaults = [3150, 2900, 1000, 2600, 2650, 1100]
        density = [
            st.number_input(
                n + " 밀도",
                min_value=100,
                value=d,
                key=f"density_{i}"
            )
            for i, (n, d) in enumerate(
                zip(names, defaults)
            )
        ]

with tabs[2]:
    st.header("03. 재료 단가 설정")
    st.caption("초기 단가는 분석용 가정값입니다.")

    defaults = [130, 80, 2, 22, 24, 1800]

    prices = [
        st.number_input(
            n + " 단가 (원/kg)",
            min_value=0,
            value=d,
            key=f"price_{i}"
        )
        for i, (n, d) in enumerate(
            zip(names, defaults)
        )
    ]

def calculate(w, ratio):
    binder = w / (ratio / 100)
    cement = binder * (1 - replacement / 100)
    mineral = binder * replacement / 100
    chemical = binder * admixture / 100

    volume = (
        1
        - w / density[2]
        - cement / density[0]
        - mineral / density[1]
        - chemical / density[5]
        - air / 100
    )

    fine = volume * sand / 100 * density[3]
    coarse = volume * (1 - sand / 100) * density[4]

    masses = np.array([
        cement, mineral, w,
        fine, coarse, chemical
    ])

    cost = float(np.dot(masses, prices))

    valid = (
        volume > 0
        and ratio <= cap
        and ratio <= REF[f][0]
        and low <= w <= high
        and w <= 185
    )

    return masses, cost, valid

masses, cost, valid = calculate(water, wb)

with tabs[0]:
    st.divider()

    a, b, c, d = st.columns(4)

    a.metric("목표 배합강도", f"{fcr:.2f} MPa")
    b.metric("목표 슬럼프", f"{slump} mm")
    c.metric(
        "총 결합재량",
        f"{masses[0] + masses[1]:.1f} kg"
    )
    d.metric("예상 재료비", f"{cost:,.0f}원")

    mix = pd.DataFrame({
        "재료": names,
        "배합량 (kg/m³)": masses.round(2),
        "재료비 (원/m³)": (
            masses * prices
        ).round(0)
    })

    st.subheader("콘크리트 1m³ 재료 구성")
    st.bar_chart(
        mix.set_index("재료")["배합량 (kg/m³)"]
    )
    st.dataframe(mix, use_container_width=True)

    if valid:
        st.success("초기 배합 참고 조건 충족")
    else:
        st.warning("배합 조건 재검토 필요")

    st.caption(
        "목표 배합강도는 기준 계산값이며 "
        "실측 강도 예측값이 아닙니다."
    )

with tabs[1]:
    st.header("02. 자동 배합 후보 최적화")

    candidates = []

    for w in range(low, high + 1):
        for r in range(
            max(25, REF[f][0] - 5),
            REF[f][0] + 1
        ):
            m, p, ok = calculate(w, r)

            if ok:
                candidates.append({
                    "단위수량": w,
                    "W/B (%)": r,
                    "결합재량": m[0] + m[1],
                    "재료비 (원/m³)": p
                })

    if candidates:
        ranking = pd.DataFrame(candidates)
        ranking = ranking.sort_values(
            "재료비 (원/m³)"
        ).reset_index(drop=True)

        ranking.index += 1

        best = ranking.iloc[0]

        a, b, c = st.columns(3)

        a.metric("적합 초기 후보", len(ranking))
        b.metric(
            "최저 후보 재료비",
            f"{best['재료비 (원/m³)']:,.0f}원"
        )
        c.metric(
            "추천 W/B",
            f"{best['W/B (%)']:.0f}%"
        )

        st.dataframe(
            ranking.round(2),
            use_container_width=True
        )

        st.download_button(
            "배합 후보 전체 CSV 저장",
            ranking.to_csv().encode("utf-8-sig"),
            "mix_candidates.csv"
        )

        st.info(
            "최저 비용 후보: 단위수량 "
            f"{best['단위수량']:.0f}kg/m³, "
            f"W/B {best['W/B (%)']:.0f}%. "
            "배합설계 메뉴에서 해당 값을 설정하세요."
        )
    else:
        st.warning("조건을 만족하는 후보가 없습니다.")

    st.caption(
        "규칙 기반 비용 탐색이며 실제 강도 및 "
        "슬럼프 충족 여부는 시험으로 확인해야 합니다."
    )

with tabs[2]:
    st.divider()

    _, base_cost, _ = calculate(
        (low + high) / 2,
        REF[f][0]
    )

    saving = base_cost - cost

    a, b, c = st.columns(3)

    a.metric("현재 재료비", f"{cost:,.0f}원/m³")
    b.metric("예상 비용 차이", f"{saving:,.0f}원/m³")
    c.metric(
        "전체 생산 비용 차이",
        f"{saving * quantity:,.0f}원"
    )

    st.bar_chart(pd.DataFrame({
        "재료비": [base_cost, cost]
    }, index=["연구 참고 배합", "현재 배합"]))

    st.dataframe(mix, use_container_width=True)

    st.caption(
        "가정 단가에 따른 재료비 비교이며 "
        "실제 생산비 절감 실적은 아닙니다."
    )

with tabs[3]:
    st.header("04. 연구 데이터 분석")

    research = pd.DataFrame({
        "호칭강도": list(REF),
        "평균 압축강도": [x[3] for x in REF.values()],
        "표준편차": [x[1] for x in REF.values()],
        "물-결합재비": [x[0] for x in REF.values()]
    })

    st.subheader("호칭강도와 평균 압축강도 비교")

    graph = research[[
        "호칭강도", "평균 압축강도"
    ]].copy()

    graph.index = graph["호칭강도"].astype(str)

    st.bar_chart(graph.rename_axis("강도 구분"))

    st.subheader("강도별 물-결합재비")

    st.line_chart(
        research.set_index("호칭강도")[
            "물-결합재비"
        ]
    )

    st.dataframe(
        research, use_container_width=True
    )

    st.caption(
        "출처: 과제 제공 콘크리트 배합설계 "
        "표준 지침 개발 연구보고서 집계 통계"
    )

with tabs[4]:
    st.header("05. 머신러닝 성능 예측")

    st.info(
        "원본 엑셀을 업로드하여 실제 AI 모델을 "
        "학습하고 검증할 수 있습니다."
    )

    file = st.file_uploader(
        "레미콘 데이터 업로드",
        type=["xlsx"]
    )

    if file is not None:
        try:
            book = pd.ExcelFile(file)

            sheet = st.selectbox(
                "엑셀 시트", book.sheet_names
            )

            header = st.number_input(
                "열 제목 행 번호 (첫 행=0)",
                min_value=0, value=0
            )

            df = pd.read_excel(
                book,
                sheet_name=sheet,
                header=int(header)
            )

            df.columns = df.columns.astype(str)

            st.dataframe(df.head(15))

            target = st.selectbox(
                "예측할 실측 성능",
                df.columns
            )

            group = st.selectbox(
                "공장 식별 열",
                [x for x in df.columns if x != target]
            )

            features = st.multiselect(
                "생산 전 알 수 있는 수치형 배합 변수",
                [
                    x for x in df.columns
                    if x not in [target, group]
                ]
            )

            st.warning(
                "시험 후 측정한 강도, 슬럼프 및 "
                "합격 여부는 입력 변수에서 제외하세요."
            )

            if st.button("AI 모델 학습 및 검증"):
                if not features:
                    st.error("입력 변수를 선택하세요.")
                else:
                    data = df[
                        features + [target, group]
                    ].copy()

                    for col in features + [target]:
                        data[col] = pd.to_numeric(
                            data[col], errors="coerce"
                        )

                    data = data.replace(
                        [np.inf, -np.inf], np.nan
                    ).dropna().drop_duplicates()

                    if (
                        len(data) < 30
                        or data[group].nunique() < 5
                    ):
                        st.error(
                            "공장별 검증에 필요한 "
                            "데이터가 부족합니다."
                        )
                    else:
                        X = data[features]
                        y = data[target]

                        splitter = GroupShuffleSplit(
                            n_splits=1,
                            test_size=0.2,
                            random_state=42
                        )

                        train, test = next(
                            splitter.split(
                                X, y, data[group]
                            )
                        )

                        models = {
                            "Random Forest":
                                RandomForestRegressor(
                                    n_estimators=200,
                                    min_samples_leaf=3,
                                    random_state=42
                                ),
                            "Gradient Boosting":
                                GradientBoostingRegressor(
                                    random_state=42
                                )
                        }

                        results = []

                        with st.spinner("AI 모델 학습 중..."):
                            for name, model in models.items():
                                model.fit(
                                    X.iloc[train],
                                    y.iloc[train]
                                )

                                pred = model.predict(
                                    X.iloc[test]
                                )

                                results.append({
                                    "모델": name,
                                    "MAE": mean_absolute_error(
                                        y.iloc[test], pred
                                    ),
                                    "RMSE": np.sqrt(
                                        mean_squared_error(
                                            y.iloc[test], pred
                                        )
                                    ),
                                    "R²": r2_score(
                                        y.iloc[test], pred
                                    )
                                })

                                st.subheader(name)

                                st.scatter_chart(
                                    pd.DataFrame({
                                        "실측값": y.iloc[
                                            test
                                        ].to_numpy(),
                                        "예측값": pred
                                    }),
                                    x="실측값",
                                    y="예측값"
                                )

                        report = pd.DataFrame(results)

                        st.dataframe(report)

                        st.download_button(
                            "AI 검증 결과 저장",
                            report.to_csv(
                                index=False
                            ).encode("utf-8-sig"),
                            "ai_validation.csv"
                        )

        except Exception as e:
            st.error(f"데이터 처리 오류: {e}")

    st.caption(
        "AI 검증 기능은 배합 후보 자동 탐색과 "
        "아직 연동되지 않았습니다."
    )

with tabs[5]:
    st.header("06. 품질 및 안정성 검토")

    conditions = {
        "단위수량 185kg/m³ 이하": water <= 185,
        "설정 내구성 W/B 제한": wb <= cap,
        "강도군 W/B 참고값": wb <= REF[f][0],
        "슬럼프별 단위수량 범위": low <= water <= high,
        "재료량 유효성": bool(np.all(masses >= 0))
    }

    for name, ok in conditions.items():
        if ok:
            st.success(name + " : 충족")
        else:
            st.error(name + " : 재검토")

    st.subheader("시험배합 결과 입력")

    tested = st.checkbox("실제 시험배합 실시 완료")

    strength_test = st.number_input(
        "28일 실측 압축강도 (MPa)",
        min_value=0.0, value=0.0
    )

    slump_test = st.number_input(
        "실측 슬럼프 (mm)",
        min_value=0.0, value=0.0
    )

    air_test = st.number_input(
        "실측 공기량 (%)",
        min_value=0.0, value=0.0
    )

    tolerance = st.number_input(
        "슬럼프 허용편차 (mm)",
        min_value=0.0, value=25.0
    )

    if tested:
        if strength_test >= fcr:
            st.success("실측 강도: 목표 배합강도 이상")
        else:
            st.warning("실측 강도: 목표 배합강도 미만")

        if abs(slump_test - slump) <= tolerance:
            st.success("슬럼프 설정 허용범위 충족")
        else:
            st.warning("슬럼프 설정 허용범위 초과")

    checks = [
        "적용 시방서 확인",
        "재료 품질 및 밀도 확인",
        "골재 함수율 보정",
        "시험배합 및 재료분리 확인",
        "압축강도 및 공기량 검토",
        "책임기술자 검토"
    ]

    completed = sum(
        st.checkbox(x, key=f"check_{i}")
        for i, x in enumerate(checks)
    )

    st.progress(completed / len(checks))

    st.write(f"검토 진행률: {completed}/{len(checks)}")

    st.caption(
        "단일 시험 결과만으로 실제 생산 배합의 "
        "합격 여부를 확정하지 않습니다."
    )

with tabs[6]:
    st.header("07. 종합 배합설계 결과서")

    st.write("프로젝트:", project)
    st.write("목표 호칭강도:", f, "MPa")
    st.write("목표 배합강도:", round(fcr, 2), "MPa")
    st.write("목표 슬럼프:", slump, "mm")
    st.write("시공 계절:", season)
    st.write("물-결합재비:", wb, "%")
    st.write("잔골재율:", sand, "%")

    final = mix.copy()

    final["총 필요량 (t)"] = (
        masses * quantity / 1000
    ).round(3)

    st.dataframe(final, use_container_width=True)

    st.metric(
        "전체 예상 재료비",
        f"{cost * quantity:,.0f}원"
    )

    text = (
        "SMART 콘크리트 배합설계 결과서\n"
        f"프로젝트: {project}\n"
        f"호칭강도: {f} MPa\n"
        f"목표 배합강도: {fcr:.2f} MPa\n"
        f"목표 슬럼프: {slump} mm\n"
        f"물-결합재비: {wb}%\n"
        f"잔골재율: {sand}%\n"
        f"생산량: {quantity} m³\n"
        f"재료비: {cost:,.0f} 원/m³\n"
        f"총 재료비: {cost * quantity:,.0f} 원\n\n"
        + final.to_string(index=False)
        + "\n\n시험배합 검토용 연구 결과입니다."
    )

    st.download_button(
        "종합 결과서 다운로드",
        text.encode("utf-8-sig"),
        "SMART_mix_report.txt"
    )

    st.download_button(
        "배합설계 결과 CSV 다운로드",
        final.to_csv(
            index=False
        ).encode("utf-8-sig"),
        "SMART_mix_design.csv"
    )

st.divider()

st.caption(
    "SMART CONCRETE MIX DESIGN | "
    "국민대학교 토목공학 프로젝트 | "
    "연구 및 시험배합 검토용"
)
