import streamlit as st
import datetime
import pandas as pd
import os
import base64
from streamlit_gsheets import GSheetsConnection

# 페이지 기본 설정
st.set_page_config(page_title="체육센터 통합 안전&수질 관리", page_icon="🏊‍♂️", layout="wide")

st.title("🏊‍♂️ 체육센터 수질 관리 & 현장 안전점검 시스템")
st.caption("신규 개관 대비 수질 예측 및 미끄럼 사고 예방 증빙 관리")

# 구글 시트 연동
conn = st.connection("gsheets", type=GSheetsConnection)

# 이미지 저장 폴더 생성 (GitHub 저장소 내 영구 보존용)
IMAGE_DIR = "uploaded_images"
if not os.path.exists(IMAGE_DIR):
    os.makedirs(IMAGE_DIR)

tab1, tab2, tab3 = st.tabs(["💧 수영장 수질 예측&대응", "🧹 바닥 안전점검 일지", "📊 누적 데이터 확인 및 다운로드"])

# ---------------------------------------------------------
# TAB 1: 수영장 수질 관리
# ---------------------------------------------------------
with tab1:
    st.subheader("폭염 대비 수영장 수질/수온 제어 계산기")
    st.info("💡 폭염 시 이용객 땀 분비 증가로 잔류염소가 급감합니다. 수치를 입력하면 즉시 권장 조치를 계산합니다.")
    
    col1, col2 = st.columns(2)
    with col1:
        temp = st.number_input("현재 수온 (°C)", min_value=20.0, max_value=35.0, value=28.5, step=0.1)
        cl = st.number_input("잔류염소 농도 (mg/L)", min_value=0.0, max_value=3.0, value=0.35, step=0.05)
    with col2:
        ph = st.number_input("pH 수치", min_value=6.0, max_value=8.5, value=7.4, step=0.1)
        users = st.number_input("현재/예상 입장객 수 (명)", min_value=0, max_value=300, value=120)

    if st.button("🚨 수질 상태 분석 및 조치사항 출력", type="primary"):
        st.markdown("---")
        if cl < 0.4:
            st.error(f"⚠️ **[경고] 잔류염소 농도 미달! (현재 {cl} mg/L / 법정 기준: 0.4 ~ 1.0 mg/L)**")
            st.warning(f"👉 **즉시 조치 권장사항:**\n"
                       f"1. 입장객({users}명) 및 수온({temp}°C) 상승으로 염소 소모가 가속화되었습니다.\n"
                       f"2. **차아염소산나트륨 추가 투입**을 즉시 실시하세요.\n"
                       f"3. 수온이 높을 경우 **냉수 투입량 및 물 교체 비율을 증가**시켜 수온을 낮추세요.")
        elif cl > 1.0:
            st.warning(f"⚠️ **[주의] 잔류염소 농도 초과 (현재 {cl} mg/L)** -> 약품 투입 투여량을 줄이세요.")
        else:
            st.success("✅ **[정상] 잔류염소 수치가 법정 적정 범위 내에 있습니다.**")

        if temp >= 29.0:
            st.info(f"🌡️ **수온 고온 경고 ({temp}°C):** 수온 상승 시 세균 증식이 빨라지므로 냉수 밸브 개방을 권장합니다.")

# ---------------------------------------------------------
# TAB 2: 바닥 안전점검 일지 (사진 영구 첨부 기능)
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
            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            photo_info = ""
            
            if uploaded_image is not None:
                # 이미지 파일 영구 저장
                time_tag = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
                file_name = f"{time_tag}_{cleaner_name}.png"
                file_path = os.path.join(IMAGE_DIR, file_name)
                
                with open(file_path, "wb") as f:
                    f.write(uploaded_image.getbuffer())
                
                # 저장 완료 표시 및 링크 생성
                photo_info = f"저장 완료 ({file_name})"
            
            new_data = pd.DataFrame([{
                "일시": now_str,
                "구역": location,
                "주체": cleaner_type,
                "담당자": cleaner_name,
                "상태": status,
                "조치내용": note,
                "사진정보": photo_info
            }])
            
            try:
                existing_data = conn.read(ttl=0)
                updated_df = pd.concat([existing_data, new_data], ignore_index=True)
                conn.update(data=updated_df)
                st.success(f"✅ [{now_str}] {location} 점검 일지와 사진 파일이 성공적으로 영구 저장되었습니다!")
            except Exception as e:
                st.error(f"구글 시트 연동 오류: {e}")

# ---------------------------------------------------------
# TAB 3: 누적 데이터 확인 및 다운로드
# ---------------------------------------------------------
with tab3:
    st.subheader("📋 구글 시트 실시간 누적 데이터")
    
    try:
        df = conn.read(ttl=0)
        if not df.empty:
            st.dataframe(df, use_container_width=True)
            
            # 저장된 사진 조회 기능
            st.markdown("---")
            st.subheader("🖼️ 저장된 현장 사진 열람")
            if os.path.exists(IMAGE_DIR):
                img_files = os.listdir(IMAGE_DIR)
                if img_files:
                    selected_img = st.selectbox("확인할 사진 파일을 선택하세요:", img_files)
                    if selected_img:
                        img_path = os.path.join(IMAGE_DIR, selected_img)
                        st.image(img_path, caption=selected_img, width=400)
                else:
                    st.write("저장된 사진 파일이 없습니다.")

            csv = df.to_csv(index=False).encode('utf-8-sig')
            st.download_button(
                label="📥 전체 점검 일지 엑셀(CSV) 다운로드",
                data=csv,
                file_name=f"안전점검일지_누적_{datetime.date.today()}.csv",
                mime="text/csv",
            )
        else:
            st.write("아직 등록된 점검 데이터가 없습니다.")
    except Exception as e:
        st.info("구글 시트 데이터 로딩 중입니다.")
