"""Storyboard-driven procedural 3D CGI renderer for Shorts Forge."""
import bpy, math, json, sys, hashlib
from mathutils import Vector

def arg(flag, default):
    a=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    return a[a.index(flag)+1] if flag in a and a.index(flag)+1<len(a) else default
TOPIC=arg("--topic","science").lower()
PATH=arg("--storyboard","")
OUT=arg("--output","/tmp/shortsforge.mp4")
FPS=int(arg("--fps","12")); SECONDS=int(arg("--seconds","60"))
W=int(arg("--width","540")); H=int(arg("--height","960"))
with open(PATH,encoding="utf-8") as f: STORY=json.load(f)
SCENES=STORY.get("scenes",[])
if len(SCENES)!=10: raise RuntimeError("Renderer requires ten storyboard scenes")

bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
for block in list(bpy.data.meshes)+list(bpy.data.curves)+list(bpy.data.materials)+list(bpy.data.cameras)+list(bpy.data.lights):
    if block.users==0:
        try: block.user_clear(); block.remove()
        except: pass

def material(name,color,metal=0.0,rough=.38):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value=(*color,1); bs.inputs["Metallic"].default_value=metal; bs.inputs["Roughness"].default_value=rough
    return m
MAT={
 "dark":material("Charcoal studio",(0.012,.018,.027),.08,.55),
 "ivory":material("Matte porcelain",(.72,.76,.78),.16,.3),
 "metal":material("Brushed aluminium",(.38,.46,.52),.78,.25),
 "blue":material("Scene accent blue",(.035,.28,.58),.28),
 "cyan":material("Scene accent cyan",(.04,.58,.68),.2),
 "amber":material("Scene accent amber",(.86,.34,.07),.25),
 "green":material("Botanical accent",(.12,.38,.2),.05,.42),
 "red":material("Biological accent",(.62,.08,.11),.05,.38),
 "white":material("Highlight",(.9,.92,.88),.12,.3)
}
def finish(o,mat,bevel=0):
    o.data.materials.append(MAT[mat])
    if bevel and o.type=="MESH":
        mod=o.modifiers.new("Soft machined edges","BEVEL"); mod.width=bevel; mod.segments=2
    return o
def cube(name,loc,scale,mat="ivory",bevel=.06):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc); o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return finish(o,mat,bevel)
def sphere(name,loc,scale,mat="ivory"):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,location=loc); o=bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return finish(o,mat)
def cyl(name,loc,r,depth,mat="metal",rot=(0,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=r,depth=depth,location=loc,rotation=rot); return finish(bpy.context.object,mat,.025)
def torus(name,loc,r,minor,mat="metal",rot=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(major_segments=40,minor_segments=10,location=loc,major_radius=r,minor_radius=minor,rotation=rot); return finish(bpy.context.object,mat)
def cone(name,loc,r,depth,mat="ivory"):
    bpy.ops.mesh.primitive_cone_add(vertices=40,radius1=r,radius2=.05,depth=depth,location=loc); return finish(bpy.context.object,mat,.025)
def line(name,pts,mat="cyan",width=.018):
    c=bpy.data.curves.new(name,"CURVE"); c.dimensions="3D"; c.bevel_depth=width; c.bevel_resolution=2
    sp=c.splines.new("POLY"); sp.points.add(len(pts)-1)
    for p,co in zip(sp.points,pts): p.co=(*co,1)
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); return finish(o,mat)
def gear(name,loc,r,mat):
    base=cyl(name+" hub",loc,r*.72,.24,mat)
    torus(name+" toothed rim",loc,r*.86,.11,mat)
    for i in range(12):
        a=2*math.pi*i/12
        cube(name+" tooth",(loc[0]+math.cos(a)*r*.92,loc[1],loc[2]+math.sin(a)*r*.92),(r*.32,.22,r*.24),mat,.025)
    return base
def accent_for(label):
    t=label.lower()
    if any(k in t for k in ["sun","star","heat","energy","solar"]): return "amber"
    if any(k in t for k in ["leaf","root","plant","chloroplast","stem"]): return "green"
    if any(k in t for k in ["blood","heart","artery","vein","lava","magma"]): return "red"
    if any(k in t for k in ["water","ocean","river","planet","moon","atmosphere"]): return "blue"
    if any(k in t for k in ["circuit","signal","electric","processor","sensor"]): return "cyan"
    return "metal"

def component(label,i,accent,scene_text):
    t=label.lower(); x=((i%3)-1)*1.0; z=((i//3)-.5)*.85
    metal="metal" if i%2==0 else "ivory"
    if any(k in t for k in ["gear","tooth","sprocket","wheel","planetary"]): return gear(label,(x,0,z),.52,accent)
    if any(k in t for k in ["orbit","orbital path"]): return torus(label,(x,0,z),.72,.025,accent,(math.pi/2,0,0))
    if any(k in t for k in ["sun","star core","stellar core"]): return sphere(label,(x,0,z),(.52,.52,.52),"amber")
    if any(k in t for k in ["planet","moon","earth"]): return sphere(label,(x,0,z),(.42,.42,.42),accent)
    if "atmosphere" in t:
        o=sphere(label,(x,0,z),(.62,.62,.62),"cyan")
        wire=o.modifiers.new("Atmosphere shell","WIREFRAME"); wire.thickness=.012
        return o
    if any(k in t for k in ["piston","cylinder","crankshaft","rotor","clutch","valve body","torque converter"]):
        base=cyl(label,(x,0,z),.34,.72,accent)
        if any(k in t for k in ["clutch","torque"]): torus(label+" outer ring",(x,0,z),.42,.07,"metal")
        return base
    if any(k in t for k in ["processor","microchip","chip"]):
        base=cube(label,(x,0,z),(.68,.16,.68),"metal",.06)
        for k in range(4):
            line(label+" pin "+str(k),[(x-.42+k*.28,-.02,z-.45),(x-.42+k*.28,-.02,z-.62)],"metal",.018)
        return base
    if any(k in t for k in ["battery","display","screen","circuit board","device casing"]):
        return cube(label,(x,0,z),(.9,.12,.65),accent,.045)
    if any(k in t for k in ["shaft","axle","rod","stem","pipe","vessel","tube"]):
        return cyl(label,(x,0,z),.13,1.45,accent,(0,math.pi/2,0))
    if any(k in t for k in ["bearing","ring","orbit","membrane","cell wall"]):
        return torus(label,(x,0,z),.48,.12,accent,(math.pi/2,0,0))
    if any(k in t for k in ["leaf","petal","wing"]):
        o=sphere(label,(x,0,z),(.62,.12,.24),"green"); o.rotation_euler.y=(-.45 if i%2 else .45); return o
    if any(k in t for k in ["root","branch","nerve","wire","cable","trace"]):
        return line(label,[(x-.5,0,z-.45),(x,0,z),(x+.42,0,z+.55)],accent,.035)
    if any(k in t for k in ["planet","moon","star","cell","blood","atom","molecule","droplet"]):
        return sphere(label,(x,0,z),(.35,.35,.35),accent)
    if any(k in t for k in ["cloud","gas","steam","smoke"]):
        sphere(label+" core",(x,0,z),(.42,.28,.28),"white")
        return sphere(label+" lobe",(x+.25,0,z+.15),(.3,.25,.25),accent)
    if any(k in t for k in ["housing","case","shell","crust","chassis","wall"]):
        return cube(label,(x,0,z),(.9,.32,.72),metal,.12)
    if any(k in t for k in ["heart","organ","muscle","brain","flower","fruit","chamber","lung"]):
        return sphere(label,(x,0,z),(.52,.38,.62),"red" if any(k in t for k in ["heart","muscle","chamber","blood"]) else accent)
    if any(k in t for k in ["water","ocean","river","droplet","rain"]):
        return sphere(label,(x,0,z),(.3,.3,.42),"blue")
    if any(k in t for k in ["soil","ground layer","crust","rock","volcano"]):
        return cube(label,(x,0,z),(.95,.35,.72),"metal",.08)
    if any(k in t for k in ["rock","mountain","volcano","core","crystal"]):
        return cone(label,(x,0,z),.58,.95,accent)
    # Distinct tangible form for otherwise unknown named components, never a repeated abstract orb.
    shape=i%4
    if shape==0: return cube(label,(x,0,z),(.72,.42,.6),metal,.08)
    if shape==1: return cyl(label,(x,0,z),.3,.72,accent)
    if shape==2: return cone(label,(x,0,z),.42,.8,metal)
    return sphere(label,(x,0,z),(.42,.24,.32),accent)

scene_objects=[]
for idx,sc in enumerate(SCENES):
    start=idx*FPS*6+1; end=(idx+1)*FPS*6
    visual=str(sc.get("visual","")); illustration=str(sc.get("illustration","")); animation=str(sc.get("animation",""))
    camera_detail=str(sc.get("cameraDetail","")); narration=str(sc.get("voice") or sc.get("narration") or "")
    labels=sc.get("components") or []
    # The storyboard's actual component nouns drive geometry; use scene description only to choose action.
    if not isinstance(labels,list): labels=[]
    labels=[str(v)[:80] for v in labels if str(v).strip()][:8]
    if not labels: labels=[visual[:60] or TOPIC, "Internal assembly", "Moving component"]
    before_objects=set(bpy.context.scene.objects)
    group=[]
    # Build each shot from its own storyboard component list; do not inject a repeated family template.
    # Add actual storyboard-named parts; this makes the ten beats visibly different.
    for j,label in enumerate(labels):
        obj=component(label,j,accent_for(label),visual+" "+illustration)
    group=list(set(bpy.context.scene.objects)-before_objects)
    # Each scene gets a distinct physical arrangement and its own action.
    exploded=any(k in (visual+" "+illustration+" "+animation).lower() for k in ["explode","separate","apart","disassemble","reveal"])
    for j,obj in enumerate(group):
        base=obj.location.copy()
        obj.keyframe_insert(data_path="location",frame=start)
        obj.keyframe_insert(data_path="rotation_euler",frame=start)
        if exploded:
            obj.location.x += ((j%3)-1)*.7
            obj.location.z += ((j//3)-.5)*.6
        else:
            obj.rotation_euler.z += (.28 if j%2 else -.28)
        obj.keyframe_insert(data_path="location",frame=start+FPS*2)
        obj.keyframe_insert(data_path="rotation_euler",frame=start+FPS*2)
        obj.location=base
        obj.keyframe_insert(data_path="location",frame=end)
        for fr in (start,end):
            obj.hide_render=(fr!=start); obj.keyframe_insert(data_path="hide_render",frame=fr)
        # hide at previous scene boundary and show for its own shot
        if start>1:
            obj.hide_render=True; obj.keyframe_insert(data_path="hide_render",frame=start-1)
        scene_objects.append(obj)
    # Camera movement follows storyboard camera instruction, one deliberate axis per beat.
    cam_loc=[(6.2,-8.8,4.8),(7.2,-8.2,3.9),(5.5,-9.5,5.6),(6.7,-10.2,4.2)][idx%4]
    if "top" in camera_detail.lower(): cam_loc=(0,-9,8)
    elif "left" in camera_detail.lower(): cam_loc=(-7,-9,4)
    elif "right" in camera_detail.lower(): cam_loc=(7,-9,4)
    elif "orbit" in camera_detail.lower(): cam_loc=(5.8,-8.8,5.5)
    target=Vector((0,0,0))
    if idx==0:
        bpy.ops.object.camera_add(location=cam_loc); CAMERA=bpy.context.object; CAMERA.data.lens=48; bpy.context.scene.camera=CAMERA
    CAMERA.location=cam_loc; CAMERA.rotation_euler=(target-CAMERA.location).to_track_quat("-Z","Y").to_euler()
    CAMERA.keyframe_insert(data_path="location",frame=start); CAMERA.keyframe_insert(data_path="rotation_euler",frame=start)
    CAMERA.location.x += (-.65 if idx%2 else .65); CAMERA.location.z += .25
    CAMERA.keyframe_insert(data_path="location",frame=end); CAMERA.keyframe_insert(data_path="rotation_euler",frame=end)

# Studio ground and lighting
cube("Neutral studio floor",(0,0,-2.5),(200,200,.12),"ivory",0)
for loc,power,color,size in [((1,-6,7),1250,(.72,.82,1),6),((-4,3,3),1400,(.28,.45,1),5),((4,2,-.2),650,(1,.48,.2),3)]:
    bpy.ops.object.light_add(type="AREA",location=loc); l=bpy.context.object; l.data.energy=power; l.data.color=color; l.data.shape="DISK"; l.data.size=size
    l.rotation_euler=(Vector((0,0,0))-l.location).to_track_quat("-Z","Y").to_euler()
for obj in bpy.context.scene.objects:
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation="BEZIER"
def progress(scene):
    fr=scene.frame_current
    if fr%24==0 or fr==scene.frame_end: print("SHORTSFORGE_PROGRESS %d %d"%(fr,scene.frame_end),flush=True)
bpy.app.handlers.frame_change_post.append(progress)
scene=bpy.context.scene; scene.render.engine="BLENDER_EEVEE"
scene.eevee.taa_render_samples=16
scene.eevee.use_gtao=True; scene.eevee.gtao_distance=3; scene.eevee.gtao_factor=1.25
scene.eevee.use_soft_shadows=True
scene.display.shading.background_type="WORLD"; scene.display.shading.background_color=(.12,.13,.14)
scene.world.color=(.12,.13,.14); scene.render.resolution_x=W; scene.render.resolution_y=H; scene.render.resolution_percentage=100
scene.render.fps=FPS; scene.frame_start=1; scene.frame_end=FPS*SECONDS; scene.render.image_settings.file_format="FFMPEG"
scene.render.ffmpeg.format="MPEG4"; scene.render.ffmpeg.codec="H264"; scene.render.ffmpeg.constant_rate_factor="MEDIUM"
scene.render.ffmpeg.ffmpeg_preset="REALTIME"; scene.render.filepath=OUT; scene.render.threads_mode="FIXED"; scene.render.threads=1
scene.render.use_compositing=False; scene.render.use_sequencer=False; scene.frame_set(1)
bpy.ops.render.render(animation=True)
print("TOPIC_CGI_RENDER_COMPLETE "+OUT,flush=True)
