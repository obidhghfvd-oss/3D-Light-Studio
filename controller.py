import json

def export_json(df, pitch, gap, material):
    return json.dumps({'schema_version':1,'simulation_only':True,'units':'mm','source_plane':'YZ','depth_axis':'+X','pitch_mm':pitch,'gap_mm':gap,'material':material,'points':df.to_dict(orient='records')},ensure_ascii=False,indent=2)
