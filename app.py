import streamlit as st
import datetime
import pandas as pd
from streamlit_gsheets import GSheetsConnection

st.set_page_config(
    page_title="풀 닥터(Pool Doctor) - AI 수영장 수질관리",
    page_icon="🏊‍♂️",
    layout="wide",
)

st.title("🏊‍♂️ 풀 닥터(Pool Doctor) : AI가 관리하는 건강한 수영장")
st.caption("수영Pool 이용자 수와 수질데이터를 연계한 적정 약품투입량 자동산출 AI 운영 | 데이터 기반의 과학적 수질관리 체계")

conn = st.connection("gsheets", type=GSheetsConnection)

tab1, tab2 = st.tabs(["🤖 AI 약품투입량 산출 & 기록", "📊 운영데이터 누적 확인 및 다운로드"])

# ---------------------------------------------------------
# TAB 1: AI 약품투입량 산출 및 수질 데이터 기록
# ---------------------------------------------------------
with tab1:
    st.subheader("이용인원·수질데이터 기반 적정 약품투입량 자동산출")
    st.info(
        "💡 이용인원, 잔류염소, pH 및 약품투입량 등 운영데이터를 수집·분석하여 "
        "안정적인 수질 유지와 약품 사용량 최적화를 지원합니다."
    )

    col1, col2 = st.columns(2)
    with col1:
        pool_volume = st.number_input(
            "수조 용량 (톤)",
            min_value=10.0,
            max_value=5000.0,
            value=440.0,
            step=10.0,
            help="각 센터의 실제 수조 용량(톤)을 입력하세요.",
        )
        temp = st.number_input("현재 수온 (°C)", min_value=20.0, max_value=35.0, value=28.5, step=0.1)
        cl = st.number_input("현재 잔류염소 (mg/L)", min_value=0.0, max_value=3.0, value=0.35, step=0.05)
        target_cl = st.number_input("목표 잔류염소 (mg/L)", min_value=0.4, max_value=1.0, value=0.60, step=0.05)
    with col2:
        ph = st.number_input("pH 수치", min_value=6.0, max_value=8.5, value=7.4, step=0.1)
        users = st.number_input("이용인원 (명)", min_value=0, max_value=1000, value=120)
        chlorine_pct = st.number_input(
            "약품 유효염소 농도 (%)",
            min_value=1.0,
            max_value=20.0,
            value=12.0,
            step=0.5,
            help="실측 농도 또는 제품 표시 농도를 입력하세요.",
        )
        water_staff = st.text_input("수질 담당자 성명", value="이동관")

    if st.button("🤖 AI 권장 약품투입량 자동산출", type="primary"):
        st.markdown("---")
        diff_cl = target_cl - cl
        chlorine_strength = chlorine_pct / 100.0

        # 1) 이론상 권장 투입량 산출
        if diff_cl > 0:
            est_liter = (diff_cl * pool_volume) / (chlorine_strength * 1000)
            st.warning(
                f"🧮 **이론상 권장 투입량:** 약 **{est_liter:.2f} L** "
                f"(수조 {pool_volume:.0f}톤, 유효염소 {chlorine_pct:.1f}% 기준 / 목표 {target_cl:.2f} mg/L)"
            )
            st.caption("※ 이론값은 수온·오염도 등에 따른 소모량을 제외한 기준치이며, 실제 투입 후 수질 변화를 확인하며 가감하세요.")
        else:
            st.success("✅ **현재 잔류염소가 목표치 이상입니다.** 추가 투입 없이 추이를 모니터링하세요.")

        # 2) pH 상태 간단 진단
        if ph < 5.8 or ph > 8.6:
            st.error(f"⚠️ **pH 주의 ({ph:.2f}):** 법정 적정 범위(5.8 ~ 8.6)를 벗어났습니다. pH 조절제 검토가 필요합니다.")
        elif 7.2 <= ph <= 7.8:
            st.success(f"✅ **pH 최적 ({ph:.2f}):** 염소 소독 효율이 좋은 구간입니다.")

        # 3) 과거 유사 운영데이터 기반 AI 분석
        try:
            water_df = conn.read(worksheet="수질관리", ttl=0)
            if not water_df.empty and "입장객수" in water_df.columns:
                water_df["입장객수"] = pd.to_numeric(water_df["입장객수"], errors="coerce")
                water_df["수온"] = pd.to_numeric(water_df["수온"], errors="coerce")
                water_df["투입약품량(L)"] = pd.to_numeric(water_df["투입약품량(L)"], errors="coerce")

                similar = water_df[
                    (water_df["입장객수"].between(users - 20, users + 20))
                    & (water_df["수온"].between(temp - 1.0, temp + 1.0))
                    & (water_df["투입약품량(L)"] > 0)
                ]
                if len(similar) >= 2:
                    avg_dose = similar["투입약품량(L)"].mean()
                    st.info(
                        f"📊 **과거 유사 조건({len(similar)}건) 평균 투입량:** **{avg_dose:.2f} L** "
                        f"(이용인원 {users - 20}~{users + 20}명, 수온 {temp - 1.0:.1f}~{temp + 1.0:.1f}°C 기준)"
                    )
                else:
                    st.caption("ℹ️ 유사 조건의 운영데이터가 2건 이상 누적되면 AI 평균 추천량이 함께 표시됩니다.")
        except Exception:
            st.caption("ℹ️ 아직 '수질관리' 시트 데이터를 불러올 수 없습니다.")

    st.markdown("---")
    with st.form("water_log_form"):
        st.write("**실제 약품 투입 및 운영데이터 저장**")
        actual_dose = st.number_input("실제 투입한 약품량 (L)", min_value=0.0, max_value=100.0, value=0.0, step=0.1)
        water_note = st.text_input("비고 (예: 여과기 역세척 후, 냉수 보충 병행 등)")
        save_water = st.form_submit_button("💾 운영데이터 저장")

        if save_water:
            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            meta_tag = f"[용량 {pool_volume:.0f}톤 / 농도 {chlorine_pct:.1f}%]"
            new_water_row = pd.DataFrame([{
                "일시": now_str,
                "수온": temp,
                "잔류염소": cl,
                "pH": ph,
                "입장객수": users,
                "투입약품량(L)": actual_dose,
                "담당자": water_staff,
                "비고": f"{meta_tag} {water_note}".strip(),
            }])
            try:
                existing_w = conn.read(worksheet="수질관리", ttl=0)
                updated_w = pd.concat([existing_w, new_water_row], ignore_index=True)
                conn.update(worksheet="수질관리", data=updated_w)
                st.success(f"✅ [{now_str}] 운영데이터가 '수질관리' 시트에 저장되었습니다!")
            except Exception as e:
                st.error(f"저장 오류 ('수질관리' 시트 탭이 있는지 확인해 주세요): {e}")

# ---------------------------------------------------------
# TAB 2: 운영데이터 누적 확인 및 엑셀 다운로드
# ---------------------------------------------------------
with tab2:
    st.subheader("📋 수질관리 운영데이터 누적 현황")
    try:
        df = conn.read(worksheet="수질관리", ttl=0)
        if not df.empty:
            st.dataframe(df, use_container_width=True)
            csv = df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="📥 수질관리 운영데이터 엑셀(CSV) 다운로드",
                data=csv,
                file_name=f"풀닥터_수질관리데이터_{datetime.date.today()}.csv",
                mime="text/csv",
            )
        else:
            st.info("아직 등록된 운영데이터가 없습니다.")
    except Exception:
        st.info("데이터를 불러오는 중이거나 '수질관리' 시트 탭을 확인해 주세요.")
