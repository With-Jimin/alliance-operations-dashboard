"""Read-only parser and consistency checks for public sample data."""
import pandas as pd

MEMBER_COLUMNS = ["ID","Name","Owner ID","Furnace","Power(M)","Foundry L1","Foundry L2","CC L1","CC L2","Foundry Power","Truck Power"]
EVENT_COLS = {"Canyon L1":"CC L1","Canyon L2":"CC L2","Foundry L1":"Foundry L1","Foundry L2":"Foundry L2"}
TEAM_SHEETS = ["Canyon_L1","Canyon_L2","Foundry_L1","Foundry_L2"]
IMPORTS = {"Canyon":"Import_Canyon","Foundry":"Import_Foundry_Participants"}
STATUSES = ["Join","Sub"]
SHEET_WIDTHS = {"Members":11, **{s:7 if s.startswith("Foundry") else 6 for s in TEAM_SHEETS}, **{s:8 for s in IMPORTS.values()}}

def pad_rows(rows, width):
    return [list(row[:width]) + [None] * max(0, width-len(row)) for row in rows]


def clean_text(v):
    return "" if v is None or pd.isna(v) else str(v).strip()

def id_text(v):
    if isinstance(v,float) and v.is_integer():
        return str(int(v))
    return clean_text(v)

def to_number(series):
    return pd.to_numeric(series.map(clean_text).str.replace(",","",regex=False),errors="coerce")

def table(sheets, sheet, columns, required):
    vals=pad_rows(sheets[sheet],len(columns))
    if not vals or list(vals[0]) != columns:
        raise ValueError(f"{sheet}: 헤더가 예상 구조와 다릅니다. 시트 열 이름과 순서를 확인하세요.")
    d=pd.DataFrame(vals[1:],columns=columns)
    for col in required:
        d=d[d[col].map(clean_text)!=""]
    return d.reset_index(drop=True)

def parse_dashboard(sheets):
    if "Members" not in sheets:
        raise ValueError("Members 시트를 찾을 수 없습니다.")
    members=table(sheets,"Members",MEMBER_COLUMNS,["ID","Name"])
    for c in ("ID","Owner ID"):
        members[c]=members[c].map(id_text)
    for c in ("Name","Furnace",*EVENT_COLS.values()):
        members[c]=members[c].map(clean_text)
    for c in ("Power(M)","Foundry Power","Truck Power"):
        members[c]=to_number(members[c])
    team={}
    for sheet in TEAM_SHEETS:
        if sheet not in sheets:
            continue
        foundry=sheet.startswith("Foundry")
        cols=["Team","Name","Furnace","Foundry Power" if foundry else "Power(M)","Status","Owner ID"]+ (["Role"] if foundry else [])
        d=table(sheets,sheet,cols,["Team","Name"])
        for col in [c for c in cols if c not in ("Power(M)","Foundry Power")]:
            d[col]=d[col].map(clean_text)
        d[cols[3]]=to_number(d[cols[3]])
        team[sheet]=d
    validation=[]
    for event,sheet in IMPORTS.items():
        if sheet not in sheets:
            continue
        rows=pad_rows(sheets[sheet],8)
        if not rows or list(rows[0][:3]) != ["Name","Legion","Status"]:
            raise ValueError(f"{sheet}: 참가자 헤더가 예상 구조와 다릅니다.")
        expected=list(rows[1][4:8]) if len(rows)>1 else [None]*4
        inp=pd.DataFrame([list(row[:3]) for row in rows[1:] if clean_text(row[0])],columns=["Name","Legion","Status"])
        for j,(legion,status) in enumerate((("L1","Join"),("L1","Sub"),("L2","Join"),("L2","Sub"))):
            actual=int(((inp["Legion"].map(clean_text)==legion)&(inp["Status"].map(clean_text)==status)).sum())
            member_col=EVENT_COLS[f"{event} {legion}"]
            member_count=int((members[member_col]==status).sum())
            try:
                exp=int(expected[j]) if expected[j] is not None and float(expected[j]).is_integer() and float(expected[j])>=0 else None
            except (ValueError,TypeError,OverflowError):
                exp=None
            validation.append({"이벤트":event,"군단":legion,"상태":status,"예상":exp,"Import":actual,"Members":member_count,"검증":"일치" if exp is not None and exp==actual==member_count else "확인 필요"})
    out=pd.DataFrame(validation)
    return members,team,out

def participant_counts(members):
    return pd.DataFrame([{"Event":event,"Status":status,"Count":int((members[col]==status).sum())}
                         for event,col in EVENT_COLS.items() for status in STATUSES])

def event_total(members,event):
    cs=[c for name,c in EVENT_COLS.items() if name.startswith(event)]
    return int(sum(members[c].isin(STATUSES).sum() for c in cs))

def status_anomalies(members):
    unknown=sum((~members[col].isin(["",*STATUSES])).sum() for col in EVENT_COLS.values())
    return {"duplicate_ids":int(members["ID"].duplicated(keep=False).sum()),
            "unknown_status":int(unknown),
            "missing_foundry":int(members["Foundry Power"].isna().sum()),
            "missing_power":int(members["Power(M)"].isna().sum())}
