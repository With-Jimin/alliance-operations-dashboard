from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from data import *

st.set_page_config(page_title="Alliance Operations | Portfolio Demo",page_icon="📊",layout="wide")
st.markdown("""
<style>
[data-testid="stMainBlockContainer"] {
    max-width:1460px;
    /* Streamlit reserves the upper viewport for its fixed toolbar. */
    padding-top:4.75rem;
}
[data-testid="stMainBlockContainer"] h1 {
    font-size:clamp(2.4rem, 3.7vw, 3.5rem);
    font-weight:750;
    line-height:1.18;
    letter-spacing:-.045em;
}
[data-testid="stSidebar"] h2 {
    font-size:1.65rem;
    font-weight:750;
}
@media(max-width:640px) {
    [data-testid="stMainBlockContainer"] h1 {font-size:2.25rem;}
}
[data-testid="stSidebar"] {border-right:1px solid #223B55;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {opacity:1;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
    color:#B9C9DC;
}
[data-testid="stSidebar"] hr {border-color:#40556D;}
[data-testid="stSidebar"] [role="radiogroup"] > label {
    width:100%;
    box-sizing:border-box;
    border-radius:8px;
    padding:7px 10px;
    margin:0;
    transition:background-color .15s ease;
}
[data-testid="stSidebar"] [role="radiogroup"] > label:hover {
    background:#223B55;
}
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) {
    background:#2B4665;
}
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) p {
    font-weight:650;
}
[data-testid="stMetric"] {background:#FFFFFF; border:1px solid #DCE4ED;border-radius:12px;padding:18px;}
[data-testid="stMetricLabel"] p {font-size:0.88rem;font-weight:600;}
[data-testid="stMetricValue"] {font-size:2rem;color:#153C65;}
h1,h2,h3 {letter-spacing:-.035em}
div[data-testid="stVerticalBlockBorderWrapper"] {background:#FFFFFF;border-radius:12px;}
</style>
""",unsafe_allow_html=True)

st.sidebar.header("Alliance Ops", anchor=False)
st.sidebar.caption("Alliance Management · Portfolio Demo")
page=st.sidebar.radio("메뉴",["운영 현황","멤버 조회","팀 편성","데이터 검증"],label_visibility="collapsed",width="stretch")
st.sidebar.divider()
st.sidebar.subheader("데이터 소스", anchor=False)
st.sidebar.caption("가명 처리된 운영 기록 · 읽기 전용")
st.sidebar.caption("실제 운영 기록에서 연맹명, 닉네임과 계정 ID를 대체했습니다. 실시간 연동은 운영용에만 적용됩니다.")

@st.cache_data(show_spinner=False)
def load_demo():
    import json
    source = Path(__file__).resolve().parent / "demo_data.json"
    return parse_dashboard(json.loads(source.read_text(encoding="utf-8")))

COLORS=["#246CB0","#8CB5DA"]
def style(fig,height=290):
    fig.update_layout(height=height,margin=dict(l=8,r=8,t=8,b=10),paper_bgcolor="white",
                      plot_bgcolor="white",font=dict(color="#263E58",size=12),
                      legend=dict(orientation="h",yanchor="bottom",y=1.01,xanchor="right",x=1))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#E8EFF5",zeroline=False)
    return fig
def show(fig):
    st.plotly_chart(fig,width="stretch",config={"displayModeBar":False})
def fmt_num(v):
    return f"{v:,.0f}" if pd.notna(v) else "—"

def fmt_power(v, power):
    """Power(M) already stores millions; Foundry Power stores whole numbers."""
    if pd.isna(v):
        return "—"
    if power == "Power(M)":
        return f"{v:,.1f}".rstrip("0").rstrip(".") + " M"
    return f"{v:,.0f}"

def format_power_bars(fig, values, power, horizontal=True):
    # Explicit text prevents Plotly's SI-prefix shorthand (k, M, etc.).
    labels = [fmt_power(v, power) for v in values]
    fig.update_traces(
        text=labels, texttemplate="%{text}", textangle=0,
        textposition="inside" if horizontal else "outside",
        constraintext="none", cliponaxis=False,
        hovertemplate=("%{y}: %{text}" if horizontal else "%{x}: %{text}")+"<extra></extra>",
    )
    if horizontal:
        fig.update_xaxes(tickformat=",.0f", ticksuffix=" M" if power=="Power(M)" else "")
    else:
        fig.update_yaxes(tickformat=",.0f", ticksuffix=" M" if power=="Power(M)" else "")
        max_value = max((float(v) for v in values if pd.notna(v)), default=0)
        fig.update_yaxes(range=[0,max(1,max_value*1.13)])
    return fig

def data_table(df,**kwargs):
    st.dataframe(df,hide_index=True,width="stretch",**kwargs)

def render_dashboard():
    titles = {"운영 현황":"연맹 운영 현황", "멤버 조회":"멤버 조회",
              "팀 편성":"팀 편성 현황", "데이터 검증":"데이터 검증"}
    st.title(titles[page], anchor=False)
    st.caption("공개용 데모 · 가명 처리된 실제 운영 기록 · 스냅샷")
    try:
        members, teams, validation = load_demo()
    except (OSError, ValueError, KeyError):
        st.error("데모 데이터를 읽을 수 없습니다.")
        return

    if page=="운영 현황":
        st.caption("현재 데이터의 멤버, 참가 현황 및 전투력을 집계합니다.")
        k=st.columns(4)
        k[0].metric("전체 멤버",f"{len(members):,}명")
        k[1].metric("캐년 신청 (Join + Sub)",f"{event_total(members,'Canyon'):,}건")
        k[2].metric("파운더리 신청 (Join + Sub)",f"{event_total(members,'Foundry'):,}건")
        k[3].metric("평균 Foundry Power",fmt_num(members["Foundry Power"].mean()))
        a,b=st.columns([1.5,1])
        with a:
            with st.container(border=True):
                st.subheader("이벤트별 참가자", anchor=False)
                part=participant_counts(members)
                fig=px.bar(part,x="Event",y="Count",color="Status",barmode="stack",
                           color_discrete_map={"Join":COLORS[0],"Sub":COLORS[1]},
                           category_orders={"Event":list(EVENT_COLS),"Status":STATUSES},
                           labels={"Event":"","Count":"인원","Status":""})
                # Fixed horizontal integer labels; place tiny Sub sections above the stack.
                for trace in fig.data:
                    counts = [int(v) for v in trace.y]
                    text_positions = ["none" if n==0 else
                                      "outside" if trace.name=="Sub" and n<3 else "inside"
                                      for n in counts]
                    trace.update(text=[str(n) if n>0 else "" for n in counts],
                                 texttemplate="%{text}", textangle=0, textposition=text_positions,
                                 insidetextanchor="middle", constraintext="none", cliponaxis=False,
                                 insidetextfont=dict(size=13,color="white" if trace.name=="Join" else "#172B44"),
                                 outsidetextfont=dict(size=13,color="#172B44"))
                max_total=int(part.groupby("Event")["Count"].sum().max())
                fig.update_yaxes(range=[0,max(5,max_total*1.15+1)],tickformat="d")
                show(style(fig,305))
        with b:
            with st.container(border=True):
                st.subheader("용광로 레벨 분포", anchor=False)
                furnace=members["Furnace"].replace("","미입력").value_counts().rename_axis("Furnace").reset_index(name="Count")
                fig=px.bar(furnace,x="Count",y="Furnace",orientation="h",text_auto=True,color_discrete_sequence=[COLORS[0]],labels={"Furnace":"","Count":"인원"})
                fig.update_yaxes(categoryorder="total ascending")
                show(style(fig,305))
        a,b=st.columns([1,1])
        for col,power,title in [(a,"Power(M)","일반 전투력 TOP 10 (M)"),(b,"Foundry Power","파운더리 전투력 TOP 10")]:
            with col:
                with st.container(border=True):
                    st.subheader(title, anchor=False)
                    ranked=members.dropna(subset=[power]).nlargest(10,power)[["Name",power]]
                    fig=px.bar(ranked,x=power,y="Name",orientation="h",color_discrete_sequence=[COLORS[0]],labels={"Name":"",power:""})
                    fig.update_yaxes(autorange="reversed")
                    show(style(format_power_bars(fig,ranked[power],power),390))
        st.caption("참가 건수는 군단별 Join/Sub 합이며, 양 군단 중복 참가가 있는 경우 각각 집계됩니다.")
    elif page=="멤버 조회":
        st.caption("닉네임 또는 ID 검색, 용광로 레벨과 이벤트 참여 상태 필터링")
        c1,c2,c3=st.columns([1.5,1,1])
        query=c1.text_input("닉네임 / ID 검색")
        fs=c2.multiselect("용광로",sorted(x for x in members["Furnace"].unique() if x))
        event=c3.selectbox("참가 필터",["전체",*EVENT_COLS])
        d=members.copy()
        if query:
            d=d[d["Name"].str.contains(query,case=False,regex=False)|d["ID"].str.contains(query,regex=False)]
        if fs:
            d=d[d["Furnace"].isin(fs)]
        if event!="전체":
            c,dummy=st.columns([1,2])
            statuses=c.multiselect("참가 상태",STATUSES,default=STATUSES)
            d=d[d[EVENT_COLS[event]].isin(statuses)]
        st.write(f"**조회 결과: {len(d)}명**")
        data_table(d.drop(columns=["Truck Power"]),height=520,column_config={"Power(M)":st.column_config.NumberColumn(format="%.1f"),"Foundry Power":st.column_config.NumberColumn(format="%d")})
    elif page=="팀 편성":
        st.caption("가명 처리된 실제 편성 결과를 조회합니다. 편성 및 변경은 운영용 Team Manager에서 진행합니다.")
        if not teams:
            st.warning("팀 시트가 없습니다.")
            st.stop()
        options={s:s.replace("_"," ") for s in teams}
        sheet=st.selectbox("이벤트 / 군단",list(options),format_func=options.get)
        d=teams[sheet]
        power="Foundry Power" if sheet.startswith("Foundry") else "Power(M)"
        k=st.columns(3)
        k[0].metric("편성 인원",len(d))
        k[1].metric("팀 수",d["Team"].nunique())
        k[2].metric("총 전투력",fmt_power(d[power].sum(min_count=1),power))
        summary=d.groupby("Team",sort=False).agg(인원=("Name","size"),전투력=(power,"sum")).reset_index()
        for status in STATUSES:
            summary[status]=summary["Team"].map(d[d["Status"]==status].groupby("Team").size()).fillna(0).astype(int)
        # Compare stored roster with the currently selected participation column.
        event=sheet.replace("_"," ")
        current=members[members[EVENT_COLS[event]].isin(STATUSES)]
        stored_pairs=set(zip(d["Name"],d["Status"]))
        current_pairs=set(zip(current["Name"],current[EVENT_COLS[event]]))
        if len(d)!=len(current) or stored_pairs!=current_pairs:
            st.warning("저장된 팀 편성 명단과 Members의 참가 상태가 완전히 일치하지 않습니다.")
        a,b=st.columns([1,1])
        with a:
            with st.container(border=True):
                st.subheader("팀별 전투력", anchor=False)
                fig=px.bar(summary,x="Team",y="전투력",color_discrete_sequence=[COLORS[0]],labels={"Team":""})
                show(style(format_power_bars(fig,summary["전투력"],power,horizontal=False),300))
        with b:
            with st.container(border=True):
                st.subheader("팀별 인원", anchor=False)
                show(style(px.bar(summary,x="Team",y=STATUSES,barmode="stack",color_discrete_sequence=COLORS,labels={"Team":"","value":"인원","variable":""},text_auto=True),300))
        st.subheader("편성 명단", anchor=False)
        ts=st.multiselect("팀 필터",list(d["Team"].unique()))
        data_table(d[d["Team"].isin(ts)] if ts else d,height=420)
    elif page=="데이터 검증":
        st.caption("가명 처리된 운영 기록의 정합성 점검입니다. n8n 실행 이력이나 OCR 정확도를 나타내지 않습니다.")
        checks=status_anomalies(members)
        ks=st.columns(4)
        for c,(label,value) in zip(ks,[("중복 ID 행",checks["duplicate_ids"]),("알 수 없는 참가 상태",checks["unknown_status"]),("Foundry Power 미입력",checks["missing_foundry"]),("일반 전투력 미입력",checks["missing_power"])]):
            c.metric(label,value)
        with st.container(border=True):
            st.subheader("신청 인원 교차 검증", anchor=False)
            st.caption("Import 시트 E2:H2의 예상 인원 · 실제 명단에서 다시 계산한 인원 · Members 참가 인원 비교")
            if validation.empty:
                st.warning("참가자 Import 시트가 없거나 헤더 구조가 달라 검증하지 못했습니다.")
            else:
                if (validation["검증"]=="일치").all():
                    st.success("검증 가능한 모든 군단·상태의 인원수가 일치합니다.")
                else:
                    st.warning("불일치 또는 예상값 미입력 항목을 확인하세요.")
                data_table(validation)
        st.info("이력 기반 지표(실행 시간, 실패율, API 비용)는 아직 별도 로그를 수집하지 않아 표시하지 않습니다.")

render_dashboard()
