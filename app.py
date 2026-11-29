from urllib.request import urlopen

url = (
    "https://raw.githubusercontent.com/"
    "dongle2hyeok/smart-concrete-mix/main/app.py"
)

code = urlopen(url).read().decode("utf-8")

start = code.index(
    'with st.expander("📂 AI 학습 데이터 연결"'
)

end = code.index(
    'def predict(name, r):', start
)

new_code = '''
from pathlib import Path

@st.cache_data(show_spinner=False)
def load_auto_data(file_bytes):
    return load_data(file_bytes, "DF", "CY")

@st.cache_resource(show_spinner=False)
def train_auto_models(file_bytes):
    data = load_auto_data(file_bytes)
    results = {}
    errors = []

    for name in ["28일압축강도", "실측슬럼프"]:
        result, error = train_model(data, name)

        if result is not None:
            results[name] = result
        else:
            errors.append(str(error))

    return results, errors

df = None
models = {}

with st.expander("AI 학습 데이터 연결", expanded=True):

    path = Path(file).with_name("concrete_data.xlsx")

    if path.exists():
        try:
            file_bytes = path.read_bytes()
            df = load_auto_data(file_bytes)

            st.success("엑셀 데이터 자동 연결 완료")

            a, b, c = st.columns(3)

            a.metric("배합 데이터", len(df))

            b.metric(
                "압축강도 기록",
                int(df["28일압축강도"].count())
            )

            c.metric(
                "슬럼프 기록",
                int(df["실측슬럼프"].count())
            )

            with st.spinner("AI 자동 학습 및 검증 중..."):
                models, errors = train_auto_models(file_bytes)

            for error in errors:
                st.warning(error)

            if len(models) == 2:
                st.success("AI 자동 학습 완료")

            st.session_state["models"] = models

        except Exception as e:
            st.error(f"자동 연결 오류: {e}")

    else:
        st.error("concrete_data.xlsx 파일이 없습니다.")

    st.caption(
        "DF, CY 시험 결과 열과 공장 그룹 식별 체계는 "
        "원본 데이터 확인이 필요합니다."
    )

'''

code = code[:start] + new_code + code[end:]

code = code.replace(
    '"상단 AI 학습 데이터 연결에서 "',
    '"상단 데이터 자동 연결 상태를 "'
)

code = code.replace(
    '"엑셀을 업로드하고 학습하세요."',
    '"확인하세요."'
)

compile(code, "app.py", "exec")

with open("app.py", "w", encoding="utf-8") as f:
    f.write(code)

print("전체 app.py 생성 완료!")
