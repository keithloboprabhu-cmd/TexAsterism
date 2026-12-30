

def test_moved_ids_follow_a_chain_and_never_hide_a_record(tmp_path):
    from wildcatter.export import moved_ids
    p = tmp_path / "moved.csv"
    p.write_text("kind,old,new\nstartup,a,b\nstartup,b,c\nstartup,here,c\nstartup,lost,nowhere\nstartup,x,y\nstartup,y,x\ninvestor,a,z\n")
    assert moved_ids({"startup": {"c", "here"}, "investor": {"z"}}, p) == {"startup": {"a": "c", "b": "c"}, "investor": {"a": "z"}}
