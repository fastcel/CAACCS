import pandas as pd
from adaptive_selector.model import make_pipeline, predict_profiles


def test_model_predicts_all_profiles():
    rows=[]
    for sid,cpu,rtt,bw,loss in [("A",20,10,5,0),("B",50,50,100,2),("C",80,150,100,0)]:
        for i,p in enumerate(("X25519","MLKEM768","X25519MLKEM768")):
            rows.append({"scenario_id":sid,"cpu_load_target_pct":cpu,"rtt_target_ms":rtt,"bandwidth_target_mbps":bw,"packet_loss_target_pct":loss,"profile":p,"tls_median_success_ms":rtt+i+1})
    df=pd.DataFrame(rows)
    model=make_pipeline(); model.fit(df[["cpu_load_target_pct","rtt_target_ms","bandwidth_target_mbps","packet_loss_target_pct","profile"]],df["tls_median_success_ms"])
    preds=predict_profiles(model,50,50,100,2)
    assert set(preds)=={"X25519","MLKEM768","X25519MLKEM768"}
