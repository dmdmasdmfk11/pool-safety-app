import streamlit as st
import datetime
from datetime import timezone, timedelta
import pandas as pd
import os
from github import Github
from streamlit_gsheets import GSheetsConnection

# 대한민국 표준시(KST) 타임존 설정 (UTC + 9)
KST = timezone(timedelta(hours=9))

# 페이지 기본 설정
st.set_page_config(page_title="체육센터 통합 안전&수질 관리", page_icon="🏊‍♂️", layout="wide")

st.title("🏊‍♂️ 체육센터 수질 관리 & 현장 안전점검 시스템")
st.caption("신규 개관 대비 수질 예측 및 미끄럼 사고 예방 증빙 관리")

# 구글 시트 연동
conn = st.connection("gsheets", type=GSheetsConnection)

# GitHub 연동 함수 (영구 저장용)
def upload_to_github(file_bytes, filename):
    try:
        gh_token = st.secrets["github_token"].strip()
        gh_repo_name = st.secrets["github_repo"].strip()
        
        g = Github(gh_token)
        repo = g.get_repo(gh_repo_name)
        
        github_path = f"uploaded_images/{filename}"
        commit_message = f"Upload inspection photo: {filename}"
        
        try:
            contents = repo.get_contents(github_path)
            repo.update_file(contents.path, commit_message, file_bytes, contents.sha)
        except Exception:
            repo.create_file(github_path, commit_message, file_bytes)
        
        raw_url = f"https://raw.githubusercontent.com/{gh_repo_name}/main/{github_path}"
        return raw_url
    except Exception as e:
        st.error(f"GitHub 이미지 영구 저장 실패: {e}")
        return ""

tab1, tab2, tab3 = st.tabs(["⚙️ 수질 센서 점검일지", "🧹 바닥 안전점검 일지", "📊 누적 데이터 확인 및 다운로드"])

# ---------------------------------------------------------
# TAB 1: 수질 측정 및 기계실 장비 점검일지 (수질점검 시트 저장)
# ---------------------------------------------------------
with tab1:
    st.subheader("⚙️ 기계실 수질 센서 점검 및 약품 관리일지")
    st.caption("자동 투입 장비의 오차를 검증하고, 약품 재고 및 법정 수질 기준 준수 여부를 기록합니다.")
    
    with st.form("water_quality_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("##### 🔬 수질 수치 측정 (센서 vs 실측)")
            water_temp = st.number_input("수온 (°C)", min_value=10.0, max_value=40.0, value=28.5, step=0.1)
            ph_val = st.number_input("pH 수치 (실측)", min_value=6.0, max_value=9.0, value=7.4, step=0.01)
            
            sensor_cl = st.number_input("기계실 제어반(PLC) 표시 잔류염소 (mg/L)", min_value=0.0, max_value=3.0, value=0.60, step=0.01)
            manual_cl = st.number_input("DPD 시약 직접 측정 잔류염소 (mg/L)", min_value=0.0, max_value=3.0, value=0.55, step=0.01)

        with col2:
            st.markdown("##### 🧪 약품 탱크 잔여량 및 현장 정보")
            tank_level = st.slider("차염소산나트륨(염소) 탱크 잔량 (%)", 0, 100, 45)
            inspector = st.text_input("점검자 성명", value="이동관")
            memo = st.text_input("기계실 이상 유무 / 비고", value="정량펌프 정상 작동 중")
            
        submit_water = st.form_submit_button("💾 수질 점검일지 제출 (구글 시트 기록)", type="primary")

    if submit_water:
        # 1. 센서 오차 분석
        cl_diff = abs(sensor_cl - manual_cl)
        sensor_status = "정상"
        if cl_diff >= 0.1:
            sensor_status = f"경고 (오차 {cl_diff:.2f}mg/L - 영점교정 필요)"
            
        # 2. 법정 수질 기준 판정 (0.4 ~ 1.0 mg/L)
        is_legal = 0.4 <= manual_cl <= 1.0
        legal_status = "✅ 적합 (법정 기준 이내)" if is_legal else "🚨 부적합 (조치 필요)"
        
        # 3. 화면 결과 출력
        st.markdown("---")
        st.markdown("### 📊 점검 결과 분석 판정")
        
        res_col1, res_col2, res_col3 = st.columns(3)
        res_col1.metric("법정 수질 상태", "적합" if is_legal else "부적합", delta="정상 Range" if is_legal else "기준 이탈", delta_color="normal" if is_legal else "inverse")
        res_col2.metric("센서 오차 범위", f"{cl_diff:.2f} mg/L", delta="영점 상태 양호" if cl_diff < 0.1 else "영점 조정 필요", delta_color="normal" if cl_diff < 0.1 else "inverse")
        res_col3.metric("약품 탱크 잔량", f"{tank_level}%", delta="충분" if tank_level > 20 else "약품 보충 필요", delta_color="normal" if tank_level > 20 else "inverse")

        if not is_legal:
            st.error("⚠️ [법정 수질 비상] 잔류염소 수치가 법정 기준(0.4~1.0mg/L)을 벗어났습니다. 정량펌프 투입량을 수동 조정하세요.")
        if cl_diff >= 0.1:
            st.warning("⚠️ [장비 점검] 센서 측정치와 DPD 실측치 차이가 큽니다. 기계실 잔류염소 센서 세척 및 영점 교정을 진행하세요.")
        if tank_level <= 20:
            st.info("💡 [약품 관리] 염소 탱크 잔량이 20% 이하입니다. 약품 발주 또는 교체를 준비하세요.")

        # 4. 구글 시트 저장 (수질점검 전용 탭, KST 적용)
        try:
            now_str = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
            new_data = pd.DataFrame([{
                "일시": now_str,
                "구역": "수영장 기계실",
                "담당자": inspector,
                "수온(℃)": water_temp,
                "pH": ph_val,
                "PLC_Cl": sensor_cl,
                "실측_Cl": manual_cl,
                "법정판정": legal_status,
                "센서상태": sensor_status,
                "약품잔량(%)": tank_level,
                "비고": memo
            }])
            
            existing_df = conn.read(worksheet="수질점검", ttl=0)
            updated_df = pd.concat([existing_df, new_data], ignore_index=True)
            conn.update(worksheet="수질점검", data=updated_df)
            
            st.success(f"✅ [{now_str}] [수질점검] 시트에 데이터가 성공적으로 저장되었습니다!")
        except Exception as e:
            st.error(f"구글 시트 저장 실패: {e}")

# ---------------------------------------------------------
# TAB 2: 바닥 안전점검 일지 (바닥점검 시트 저장)
# ---------------------------------------------------------
with tab2:
    st.subheader("현장 바닥 미끄럼 예방 점검 등록 (보험 증빙용)")
    
    with st.form("inspection_form", clear_on_submit=True):
        col_a, col_b = st.columns(2)
        with col_a:
            location = st.selectbox("점검 구역", ["탈의실", "체육관", "다목적홀", "문체강의실", "수영장 용품실"])
            cleaner_type = st.selectbox("점검/청소 주체", ["강사/수강생 자발적 청소", "노인일자리 안전도우미", "그린매니저", "담당 직원"])
        with col_b:
            cleaner_name = st.text_input("작성자/담당자 성명", value="이동관")
            status = st.radio("바닥 상태", ["건조 완료 (이상 없음)", "수분/땀 제거 조치 완료", "조치 필요 (위험)"])
        
        note = st.text_area("특이사항 및 조치 내용", value="수업 후 바닥 땀 제거 및 건조 작업 실시함.")
        uploaded_image = st.file_uploader("📷 현장 상태 사진 첨부 (선택 사항)", type=["jpg", "jpeg", "png"])
        
        submitted = st.form_submit_button("💾 점검 일지 제출 (타임스탬프 자동 기록)")
        
        if submitted:
            now_str = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
            photo_url = ""
            
            if uploaded_image is not None:
                with st.spinner("GitHub 저장소에 사진을 영구 보존 기록 중입니다..."):
                    time_tag = datetime.datetime.now(KST).strftime('%Y%m%d_%H%M%S')
                    file_name = f"{time_tag}_{cleaner_name}.png"
                    photo_url = upload_to_github(uploaded_image.getvalue(), file_name)
            
            new_data = pd.DataFrame([{
                "일시": now_str,
                "구역": location,
                "주체": cleaner_type,
                "담당자": cleaner_name,
                "상태": status,
                "조치내용": note,
                "사진링크": photo_url
            }])
            
            try:
                existing_data = conn.read(worksheet="바닥점검", ttl=0)
                updated_df = pd.concat([existing_data, new_data], ignore_index=True)
                conn.update(worksheet="바닥점검", data=updated_df)
                st.success(f"✅ [{now_str}] {location} 점검 일지가 [바닥점검] 시트에 성공적으로 기록되었습니다!")
            except Exception as e:
                st.error(f"구글 시트 연동 오류: {e}")

# ---------------------------------------------------------
# TAB 3: 누적 데이터 확인 및 다운로드 (탭별 데이터 분리 조회)
# ---------------------------------------------------------
with tab3:
    st.subheader("📋 실시간 누적 점검 데이터")
    
    sub_tab1, sub_tab2 = st.tabs(["🧹 바닥 안전점검 데이터", "💧 수질 및 장비 점검 데이터"])
    
    # --- 바닥 점검 데이터 ---
    with sub_tab1:
        try:
            df_floor = conn.read(worksheet="바닥점검", ttl=0)
            if not df_floor.empty:
                st.dataframe(
                    df_floor, 
                    column_config={
                        "사진링크": st.column_config.LinkColumn("📷 사진 확인", help="클릭하여 저장된 현장 사진 원본을 확인합니다.")
                    },
                    use_container_width=True
                )
                csv_floor = df_floor.to_csv(index=False).encode('utf-8-sig')
                st.download_button(
                    label="📥 바닥 점검 일지 CSV 다운로드",
                    data=csv_floor,
                    file_name=f"바닥점검일지_{datetime.datetime.now(KST).strftime('%Y%m%d')}.csv",
                    mime="text/csv"
                )
            else:
                st.info("아직 등록된 바닥 점검 데이터가 없습니다.")
        except Exception as e:
            st.warning("바닥 점검 데이터를 로딩 중입니다.")

    # --- 수질 점검 데이터 ---
    with sub_tab2:
        try:
            df_water = conn.read(worksheet="수질점검", ttl=0)
            if not df_water.empty:
                st.dataframe(df_water, use_container_width=True)
                csv_water = df_water.to_csv(index=False).encode('utf-8-sig')
                st.download_button(
                    label="📥 수질 점검 일지 CSV 다운로드",
                    data=csv_water,
                    file_name=f"수질점검일지_{datetime.datetime.now(KST).strftime('%Y%m%d')}.csv",
                    mime="text/csv"
                )
            else:
                st.info("아직 등록된 수질 점검 데이터가 없습니다.")
        except Exception as e:
            st.warning("수질 점검 데이터를 로딩 중이거나 시트명이 맞지 않습니다.")
