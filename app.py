import streamlit as st
import datetime
import pandas as pd
from streamlit_gsheets import GSheetsConnection

st.set_page_config(
    page_title="풀 닥터(Pool Doctor) v2 - 스마트 수질 진단·관리",
    page_icon="🏊‍♂️",
    layout="wide",
)

st.title("🏊‍♂️ 풀 닥터(Pool Doctor) : 자동제어 보조 진단 & 평가관리")
st.caption("센서 신뢰성 검증 · 약품/소모품 교체 주기 예측 · 월간 평가/보고용 데이터 자동 집계")

conn = st.connection("gsheets", type=GSheetsConnection)

# 현장 기본 설정값 (오차 허용 기준)
CL_TOLERANCE = 0.15   # 잔류염소 실측-센서 허용 오차 (mg/L)
PH_TOLERANCE = 0.20   # pH 실측-센서 허용 오차

tab1, tab2, tab3 = st.tabs([
    "🔬 1. 센서 검증 & 이상 진단",
    "🧴 2. 약품·소모품 교체 관리",
    "📊 3. 평가·보고용 리포트",
])

# ---------------------------------------------------------
# TAB 1: 센서 검증 & 정량펌프 이상 감지기
# ---------------------------------------------------------
with tab1:
    st.subheader("자동 수질측정 센서 신뢰성 검증 (DPD 실측 vs 센서값)")
    st.info("주 1~2회 또는 교정 전후에 **실측값과 컨트롤러 센서값**만 입력하면 오차를 계산하고 점검 필요 여부를 자동 판정합니다.")

    with st.form("sensor_check_form"):
        col1, col2 = st.columns(2)
        with col1:
            real_cl = st.number_input("실측 잔류염소 (mg/L)", min_value=0.0, max_value=3.0, value=0.60, step=0.05)
            sensor_cl = st.number_input("센서 표시 잔류염소 (mg/L)", min_value=0.0, max_value=3.0, value=0.58, step=0.05)
            staff_s = st.text_input("점검 담당자", value="이동관")
        with col2:
            real_ph = st.number_input("실측 pH", min_value=5.0, max_value=9.5, value=7.40, step=0.05)
            sensor_ph = st.number_input("센서 표시 pH", min_value=5.0, max_value=9.5, value=7.45, step=0.05)
            note_s = st.text_input("비고 (예: 센서 세척 후, 버퍼액 교정 완료 등)")

        submitted_s = st.form_submit_button("🔍 센서 오차 진단 및 기록 저장", type="primary")

        if submitted_s:
            diff_cl = abs(real_cl - sensor_cl)
            diff_ph = abs(real_ph - sensor_ph)

            cl_ok = diff_cl <= CL_TOLERANCE
            ph_ok = diff_ph <= PH_TOLERANCE

            if cl_ok and ph_ok:
                verdict = "정상"
                st.success(f"✅ **센서 정상** — 잔류염소 오차: `{diff_cl:.2f}` mg/L / pH 오차: `{diff_ph:.2f}`")
            else:
                issues = []
                if not cl_ok:
                    issues.append(f"잔류염소 오차({diff_cl:.2f})")
                if not ph_ok:
                    issues.append(f"pH 오차({diff_ph:.2f})")
                verdict = f"교정필요({', '.join(issues)})"
                st.error(f"⚠️ **센서 세척/교정 점검 필요** — {', '.join(issues)} (허용기준: CL ±{CL_TOLERANCE}, pH ±{PH_TOLERANCE})")

            # 법정 수질 기준(잔류염소 0.4~1.0, pH 5.8~8.6) 참고 안내
            if not (0.4 <= real_cl <= 1.0):
                st.warning(f"참고: 실측 잔류염소({real_cl:.2f} mg/L)가 권장 범위(0.4~1.0)를 벗어났습니다.")
            if not (5.8 <= real_ph <= 8.6):
                st.warning(f"참고: 실측 pH({real_ph:.2f})가 법정 기준(5.8~8.6)을 벗어났습니다.")

            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            new_row = pd.DataFrame([{
                "일시": now_str,
                "실측_잔류염소": real_cl,
                "센서_잔류염소": sensor_cl,
                "실측_pH": real_ph,
                "센서_pH": sensor_ph,
                "판정": verdict,
                "담당자": staff_s,
                "비고": note_s,
            }])
            try:
                existing = conn.read(worksheet="센서검증", ttl=0)
                updated = pd.concat([existing, new_row], ignore_index=True)
                conn.update(worksheet="센서검증", data=updated)
                st.caption(f"💾 [{now_str}] '센서검증' 시트에 저장되었습니다.")
            except Exception as e:
                st.error(f"저장 오류 ('센서검증' 시트 탭과 1행 제목을 확인해 주세요): {e}")

# ---------------------------------------------------------
# TAB 2: 약품·소모품 교체 주기 & 소모량 이상 알리미
# ---------------------------------------------------------
with tab2:
    st.subheader("약품·소모품 교체 기록 및 다음 교체일 예측")
    st.info("매일 입력할 필요 없이, **약품 통이나 소모품을 교체할 때 한 번만 기록**하면 다음 교체 예상일과 소모 추이를 자동 계산합니다.")

    with st.form("chem_replace_form"):
        col1, col2 = st.columns(2)
        with col1:
            chem_name = st.selectbox(
                "약품 / 소모품명",
                ["차아염소산나트륨(아비타 5000)", "응집제(아쿠아필)", "세정제(아쿠아크린 3000)", "규조토(CELITE)", "pH 조절제", "기타"],
            )
            qty = st.number_input("교체량 / 투입량", min_value=0.1, max_value=1000.0, value=1.0, step=0.5)
            unit = st.selectbox("단위", ["통(말)", "L", "kg", "포"])
        with col2:
            unit_price = st.number_input("단가(원, 선택)", min_value=0, max_value=10000000, value=0, step=1000)
            staff_c = st.text_input("작업 담당자", value="이동관")
            note_c = st.text_input("비고 (예: 재고 잔여 2통, 정량펌프 튜브 점검 병행)")

        submitted_c = st.form_submit_button("📦 교체 기록 저장 및 주기 분석", type="primary")

        if submitted_c:
            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            new_row = pd.DataFrame([{
                "교체일시": now_str,
                "약품명": chem_name,
                "교체량": qty,
                "단위": unit,
                "예상단가(원)": unit_price,
                "담당자": staff_c,
                "비고": note_c,
            }])
            try:
                existing = conn.read(worksheet="약품교체", ttl=0)
                updated = pd.concat([existing, new_row], ignore_index=True)
                conn.update(worksheet="약품교체", data=updated)
                st.success(f"✅ [{now_str}] '{chem_name}' {qty}{unit} 교체 기록이 저장되었습니다!")
            except Exception as e:
                st.error(f"저장 오류 ('약품교체' 시트 탭과 1행 제목을 확인해 주세요): {e}")

    # 약품별 최근 교체 주기 & 다음 교체 예상일 표시
    st.markdown("---")
    st.markdown("**📅 약품별 교체 주기 및 다음 발주/교체 예상일**")
    try:
        chem_df = conn.read(worksheet="약품교체", ttl=0)
        if not chem_df.empty and "교체일시" in chem_df.columns:
            chem_df["교체일시_dt"] = pd.to_datetime(chem_df["교체일시"], errors="coerce")
            chem_df = chem_df.dropna(subset=["교체일시_dt"]).sort_values("교체일시_dt")

            rows = []
            for name, grp in chem_df.groupby("약품명"):
                last_dt = grp["교체일시_dt"].max()
                if len(grp) >= 2:
                    diffs = grp["교체일시_dt"].diff().dt.total_seconds() / 86400.0
                    avg_days = diffs.dropna().mean()
                    next_dt = (last_dt + datetime.timedelta(days=avg_days)).strftime("%Y-%m-%d")
                    cycle_str = f"약 {avg_days:.1f}일"
                else:
                    cycle_str = "데이터 부족(2건 이상 필요)"
                    next_dt = "-"
                rows.append({
                    "약품/소모품명": name,
                    "누적 교체 횟수": f"{len(grp)}회",
                    "최근 교체일": last_dt.strftime("%Y-%m-%d"),
                    "평균 교체 주기": cycle_str,
                    "다음 교체 예상일": next_dt,
                })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.caption("ℹ️ 교체 기록이 2건 이상 쌓이면 평균 주기와 다음 교체 예상일이 자동 계산됩니다.")
    except Exception:
        st.caption("ℹ️ '약품교체' 시트를 불러오는 중이거나 탭이 아직 생성되지 않았습니다.")

# ---------------------------------------------------------
# TAB 3: 평가·보고용 리포트 (지표 요약 + CSV 다운로드)
# ---------------------------------------------------------
with tab3:
    st.subheader("📈 경영평가·보고용 자동 요약 리포트")

    view_type = st.radio("조회 항목 선택", ["센서검증 이력", "약품교체 이력"], horizontal=True)

    if view_type == "센서검증 이력":
        try:
            df = conn.read(worksheet="센서검증", ttl=0)
            if not df.empty:
                total_cnt = len(df)
                normal_cnt = (df["판정"] == "정상").sum() if "판정" in df.columns else 0
                ok_rate = (normal_cnt / total_cnt * 100) if total_cnt > 0 else 0

                c1, c2, c3 = st.columns(3)
                c1.metric("총 검증 횟수", f"{total_cnt}회")
                c2.metric("센서 정상 판정", f"{normal_cnt}회")
                c3.metric("센서 정상 유지율", f"{ok_rate:.1f}%")

                st.dataframe(df, use_container_width=True)
                csv = df.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    label="📥 센서검증 이력 CSV 다운로드",
                    data=csv,
                    file_name=f"풀닥터_센서검증_{datetime.date.today()}.csv",
                    mime="text/csv",
                )
            else:
                st.info("아직 등록된 센서검증 기록이 없습니다.")
        except Exception:
            st.info("'센서검증' 시트 탭을 확인해 주세요.")
    else:
        try:
            df = conn.read(worksheet="약품교체", ttl=0)
            if not df.empty:
                total_cnt = len(df)
                total_cost = pd.to_numeric(df["예상단가(원)"], errors="coerce").fillna(0).sum() if "예상단가(원)" in df.columns else 0

                c1, c2 = st.columns(2)
                c1.metric("총 교체 기록", f"{total_cnt}건")
                c2.metric("누적 예상 비용", f"{int(total_cost):,}원")

                st.dataframe(df, use_container_width=True)
                csv = df.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    label="📥 약품교체 이력 CSV 다운로드",
                    data=csv,
                    file_name=f"풀닥터_약품교체_{datetime.date.today()}.csv",
                    mime="text/csv",
                )
            else:
                st.info("아직 등록된 약품교체 기록이 없습니다.")
        except Exception:
            st.info("'약품교체' 시트 탭을 확인해 주세요.")
