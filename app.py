import streamlit as st
import datetime
import pandas as pd
from streamlit_gsheets import GSheetsConnection

st.set_page_config(page_title="체육센터 통합 안전&수질 관리", page_icon="🏊‍♂️", layout="wide")

st.title("🏊‍♂️ 체육센터 수질 관리 & 현장 안전점검 시스템")
st.caption("신규 개관 대비 수질 예측 및 미끄럼 사고 예방 증빙 관리")

conn = st.connection("gsheets", type=GSheetsConnection)

# 수조 용량 설정 (실제 현장 용량 440톤 반영)
POOL_VOLUME_TON = 440.0

tab1, tab2, tab3 = st.tabs(["💧 수영장 수질 예측&대응", "🧹 바닥 안전점검 일지", "📊 누적 데이터 확인 및 다운로드"])

# ---------------------------------------------------------
# TAB 1: 수영장 수질 관리 (데이터 누적 + 추천)
# ---------------------------------------------------------
with tab1:
    st.subheader("수질 데이터 기록 및 약품 투입량 추천")
    
    col1, col2 = st.columns(2)
    with col1:
        temp = st.number_input("현재 수온 (°C)", min_value=20.0, max_value=35.0, value=28.5, step=0.1)
        cl = st.number_input("현재 잔류염소 (mg/L)", min_value=0.0, max_value=3.0, value=0.35, step=0.05)
        target_cl = st.number_input("목표 잔류염소 (mg/L)", min_value=0.4, max_value=1.0, value=0.60, step=0.05)
    with col2:
        ph = st.number_input("pH 수치", min_value=6.0, max_value=8.5, value=7.4, step=0.1)
        users = st.number_input("현재/예상 입장객 수 (명)", min_value=0, max_value=500, value=120)
        chlorine_pct = st.number_input("약품 유효염소 농도 (%)", min_value=1.0, max_value=20.0, value=12.0, step=0.5, help="실측 농도 또는 제품 표시 농도를 입력하세요.")
        water_staff = st.text_input("수질 담당자 성명", value="이동관")

    if st.button("🚨 권장 약품 투입량 분석", type="primary"):
        st.markdown("---")
        diff_cl = target_cl - cl
        chlorine_strength = chlorine_pct / 100.0
        
        if diff_cl > 0:
            est_liter = (diff_cl * POOL_VOLUME_TON) / (chlorine_strength * 1000)
            st.warning(f"🧮 **이론상 권장 투입량:** 약 **{est_liter:.2f} L** (수조 440톤, 유효염소 {chlorine_pct}% 기준 / 목표 {target_cl} mg/L)")
            st.caption("※ 이론값은 물의 오염도(결합염소), 수온, 햇빛 등에 따른 소모량이 제외된 수치이므로, 실제 투입 후 잔류염소 변화를 보며 가감하세요.")
        else:
            st.success("✅ **현재 잔류염소가 목표치 이상입니다.** 추가 투입 없이 추이를 지켜보세요.")

        try:
            water_df = conn.read(worksheet="수질관리", ttl=0)
            if not water_df.empty and "입장객수" in water_df.columns:
                water_df["입장객수"] = pd.to_numeric(water_df["입장객수"], errors="coerce")
                water_df["수온"] = pd.to_numeric(water_df["수온"], errors="coerce")
                water_df["투입약품량(L)"] = pd.to_numeric(water_df["투입약품량(L)"], errors="coerce")

                similar = water_df[
                    (water_df["입장객수"].between(users - 20, users + 20)) &
                    (water_df["수온"].between(temp - 1.0, temp + 1.0)) &
                    (water_df["투입약품량(L)"] > 0)
                ]
                if len(similar) >= 2:
                    avg_dose = similar["투입약품량(L)"].mean()
                    st.info(f"📊 **과거 유사 조건({len(similar)}건) 평균 투입량:** **{avg_dose:.2f} L** "
                            f"(입장객 {users-20}~{users+20}명, 수온 {temp-1.0:.1f}~{temp+1.0:.1f}°C 기준)")
                else:
                    st.caption("ℹ️ 유사 조건의 과거 데이터가 2건 이상 쌓이면 평균 추천량이 함께 표시됩니다.")
        except Exception:
            st.caption("ℹ️ 아직 '수질관리' 시트 데이터를 불러올 수 없습니다.")

    st.markdown("---")
    with st.form("water_log_form"):
        st.write("**실제 약품 투입 기록 저장**")
        actual_dose = st.number_input("실제 투입한 약품량 (L)", min_value=0.0, max_value=50.0, value=0.0, step=0.1)
        water_note = st.text_input("비고 (예: 여과기 역세척 후, 냉수 보충 병행 등)")
        save_water = st.form_submit_button("💾 수질 및 투입 기록 저장")

        if save_water:
            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            new_water_row = pd.DataFrame([{
                "일시": now_str,
                "수온": temp,
                "잔류염소": cl,
                "pH": ph,
                "입장객수": users,
                "투입약품량(L)": actual_dose,
                "담당자": water_staff,
                "비고": f"[농도 {chlorine_pct}%] {water_note}".strip()
            }])
            try:
                existing_w = conn.read(worksheet="수질관리", ttl=0)
                updated_w = pd.concat([existing_w, new_water_row], ignore_index=True)
                conn.update(worksheet="수질관리", data=updated_w)
                st.success(f"✅ [{now_str}] 수질 기록이 '수질관리' 시트에 저장되었습니다!")
            except Exception as e:
                st.error(f"저장 오류 ('수질관리' 시트 탭이 있는지 확인해 주세요): {e}")

# ---------------------------------------------------------
# TAB 2: 바닥 안전점검 일지
# ---------------------------------------------------------
with tab2:
    st.subheader("현장 바닥 미끄럼 예방 점검 등록 (보험 증빙용)")
    
    with st.form("inspection_form"):
        col_a, col_b = st.columns(2)
        with col_a:
            location = st.selectbox("점검 구역", ["탈의실", "체육관", "다목적홀", "문체강의실", "수영장 용품실"])
            cleaner_type = st.selectbox("점검/청소 주체", ["강사/수강생 자발적 청소", "노인일자리 안전도우미", "그린매니저", "담당 직원"])
        with col_b:
            cleaner_name = st.text_input("작성자/담당자 성명", value="이동관")
            status = st.radio("바닥 상태", ["건조 완료 (이상 없음)", "수분/땀 제거 조치 완료", "조치 필요 (위험)"])
        
        note = st.text_area("특이사항 및 조치 내용", value="수업 후 바닥 땀 제거 및 건조 작업 실시함.")
        submitted = st.form_submit_button("💾 점검 일지 제출 (타임스탬프 자동 기록)")
        
        if submitted:
            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            new_data = pd.DataFrame([{
                "일시": now_str,
                "구역": location,
                "주체": cleaner_type,
                "담당자": cleaner_name,
                "상태": status,
                "조치내용": note
            }])
            try:
                existing_data = conn.read(ttl=0)
                updated_df = pd.concat([existing_data, new_data], ignore_index=True)
                conn.update(data=updated_df)
                st.success(f"✅ [{now_str}] {location} 점검 일지가 구글 시트에 실시간 저장되었습니다!")
            except Exception as e:
                st.error(f"구글 시트 연동 오류: {e}")

# ---------------------------------------------------------
# TAB 3: 누적 데이터 확인 및 엑셀 다운로드
# ---------------------------------------------------------
with tab3:
    st.subheader("📋 실시간 누적 데이터")
    view_option = st.radio("조회할 데이터 선택", ["바닥 안전점검 일지", "수질관리 기록"], horizontal=True)
    
    try:
        if view_option == "바닥 안전점검 일지":
            df = conn.read(ttl=0)
            file_prefix = "안전점검일지"
        else:
            df = conn.read(worksheet="수질관리", ttl=0)
            file_prefix = "수질관리기록"

        if not df.empty:
            st.dataframe(df, use_container_width=True)
            csv = df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label=f"📥 {view_option} 엑셀(CSV) 다운로드",
                data=csv,
                file_name=f"{file_prefix}_누적_{datetime.date.today()}.csv",
                mime="text/csv",
            )
        else:
            st.info("아직 등록된 데이터가 없습니다.")
    except Exception:
        st.info("데이터를 불러오는 중이거나 시트 탭 이름이 일치하지 않습니다.")
