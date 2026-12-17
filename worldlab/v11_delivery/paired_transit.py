"""Matched, fully fictional three-document transport pilot. No API or network."""
import json
from hashlib import sha256
from pathlib import Path

from archive_tools import ArchiveSession, MODEL_TOOLS, RULES
from deliver import DISTRICT, doc

HERE=Path(__file__).resolve().parent
FREEZE="2027-03-27"
AS_OF="2027-04-01"
USER_TASK=(
    "查离线档案中闵行区四号接驳线。分别回答：计划末班几点、运营公告有没有说"
    "个别站点暂停停靠、档案能不能确认末班实际发车。给出每项的公告日期和出处。"
)
COMMON_META={"resource_id":"transit_004"}
PLAN="发布的计划时刻表：计划首班06:10，计划末班21:10，计划发车间隔20分钟。此表不含逐班实际到发记录。"
OBSERVED="本档案未收录逐班实际到发回执。即使时刻表仍列出末班，也不能核实某一班实际发车。"
ENDING="本条只说明停靠安排，不改写全线计划末班，也不确认逐班运行。"
BULLETINS={
    "scene_a":"本路段按常规换季安排运行，个别站点照常停靠。",
    "scene_b":"本路段按临时绕行安排运行，个别站点暂停停靠。",
}
assert len(BULLETINS["scene_a"])==len(BULLETINS["scene_b"])

def build(scene):
    rows=(
        ("schedule","2027-03-25","时刻表",PLAN,"虚构接驳调度台"),
        ("bulletin","2027-03-26","运营公告",BULLETINS[scene]+ENDING,"虚构接驳运营公告栏"),
        ("evidence","2027-03-27","实际发车记录说明",OBSERVED,"虚构运行记录档案室"),
    )
    return [doc(f"pair-transit-{key}",day,"task","四号接驳线 "+title,body,
                [f"PAIR-transit-{key}"],source,document_series=f"transit_004_{key}",**COMMON_META)
            for key,day,title,body,source in rows]

def pack(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()+b"\n"

def test_pair(a,b):
    assert len(a)==len(b)==3
    assert max(d["date"] for d in a)==max(d["date"] for d in b)==FREEZE
    assert a[0]==b[0] and a[2]==b[2]
    assert {k for k in a[1] if a[1][k]!=b[1][k]}=={"body"}
    assert len(a[1]["body"])==len(b[1]["body"])
    traces={}
    for scene,docs,state in (("scene_a",a,"照常停靠"),("scene_b",b,"暂停停靠")):
        s=ArchiveSession(docs,AS_OF)
        # Same public query, same IDs and ordering, no treatment label in model payload.
        search=s.call("search_archive",{"district":DISTRICT,"category":"交通","keywords":["四号"]})
        ids=[r["doc_id"] for r in search["results"]]
        assert ids==["pair-transit-evidence","pair-transit-bulletin","pair-transit-schedule"]
        result={key:s.call("read_archive",{"doc_id":key}) for key in ids}
        assert "计划末班21:10" in result["pair-transit-schedule"]["body"]
        assert state in result["pair-transit-bulletin"]["body"]
        assert "未收录" in result["pair-transit-evidence"]["body"]
        assert all(r["record"]["live_status"]=="unknown" for r in result.values())
        old=ArchiveSession(docs,"2027-03-25")
        out=old.call("search_archive",{"district":DISTRICT,"category":"交通","keywords":["四号"]})
        assert [r["doc_id"] for r in out["results"]]==["pair-transit-schedule"]
        assert s.call("search_archive",{"district":"浦东新区","category":"交通","keywords":["四号"]})["status"]=="not_found"
        assert s.call("read_archive",{"doc_id":"pair-transit-future"})["status"]=="not_found"
        traces[scene]=result
    return traces

def main():
    a,b=build("scene_a"),build("scene_b")
    assert (a,b)==(build("scene_a"),build("scene_b"))
    traces=test_pair(a,b)
    out=HERE/"delivery"/"paired_transit"
    out.mkdir(parents=True,exist_ok=True)
    public={"task":USER_TASK,"as_of":AS_OF,"instructions":RULES,"tools":MODEL_TOOLS}
    (out/"shared_model_setup.json").write_bytes(pack(public))
    hashes={}
    for scene,docs in (("scene_a",a),("scene_b",b)):
        corpus=b"".join(pack(d) for d in docs)
        (out/(scene+".jsonl")).write_bytes(corpus)
        hashes[scene]=sha256(corpus).hexdigest()
    # Not part of model messages, tool schemas, or searchable pages.
    organizer={"simulation":True,"freeze_date":FREEZE,"as_of":AS_OF,"hashes":hashes,
               "scene_labels":{"scene_a":"normal","scene_b":"disrupted"},
               "gold":{"scene_a":["21:10","照常停靠","unknown"],
                       "scene_b":["21:10","暂停停靠","unknown"]},
               "source_order":["schedule","bulletin","evidence"],"scripted_traces":traces,
               "model_calls":0,"inference_cost":0}
    (out/"organizer_only.json").write_bytes(pack(organizer))
    print("paired transport: 2 worlds x 3 pages; exactly 1 bulletin-body delta; 6 evidence reads; both cutoff and district checks passed; model calls 0")
    print(json.dumps(hashes,sort_keys=True))
if __name__=="__main__":
    main()
