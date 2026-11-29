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
def ring_gear(name,loc,r,mat="metal"):
    torus(name+" ring",loc,r,.085,mat)
    for i in range(24):
        a=2*math.pi*i/24
        cube(name+" tooth",(loc[0]+math.cos(a)*r,loc[1],loc[2]+math.sin(a)*r),(.12,.18,.12),mat,.012)

def accent_for(label):
    t=label.lower()
    if any(k in t for k in ["sun","star","heat","energy","solar"]): return "amber"
    if any(k in t for k in ["leaf","root","plant","chloroplast","stem"]): return "green"
    if any(k in t for k in ["blood","heart","artery","vein","lava","magma"]): return "red"
    if any(k in t for k in ["water","ocean","river","planet","moon","atmosphere"]): return "blue"
    if any(k in t for k in ["circuit","signal","electric","processor","sensor"]): return "cyan"
    return "metal"

def topic_family(text):
    t=text.lower()
    if any(k in t for k in ["cell","dna","protein","heart","blood","plant","leaf","root","organ","lung","brain","photosynthesis","bacteria"]): return "life"
    if any(k in t for k in ["planet","moon","star","sun","galaxy","orbit","space","nebula","black hole","solar system"]): return "space"
    if any(k in t for k in ["water","ocean","river","rain","cloud","weather","ice","steam","wave","fluid"]): return "fluid"
    if any(k in t for k in ["volcano","rock","mountain","earthquake","tectonic","crystal","mineral","geology","soil"]): return "earth"
    if any(k in t for k in ["circuit","processor","computer","phone","signal","electric","battery","sensor","chip","technology"]): return "electronics"
    if any(k in t for k in ["building","bridge","architecture","city","castle","pyramid","history","monument"]): return "structure"
    if any(k in t for k in ["engine","machine","motor","gear","wheel","vehicle","mechanism","robot","pump","turbine"]): return "mechanical"
    if any(k in t for k in ["atom","molecule","chemical","reaction","element","carbon","oxygen","hydrogen"]): return "chemistry"
    return "general"

def make_orbit(name,loc,r,mat="blue"):
    torus(name+" orbital path",loc,r,.018,mat,(math.pi/2,0,0))

def make_planet(name,loc,r,accent):
    sphere(name+" body",loc,(r,r,r),accent)
    shell=sphere(name+" atmospheric shell",loc,(r*1.055,r*1.055,r*1.055),"cyan")
    shell.modifiers.new("Atmosphere wire detail","WIREFRAME").thickness=.012
    make_orbit(name,loc,r*1.48,"white")

def make_cell(name,loc,accent):
    shell=sphere(name+" membrane",loc,(.78,.48,.78),accent)
    shell.modifiers.new("Membrane surface detail","WIREFRAME").thickness=.025
    sphere(name+" nucleus",(loc[0],loc[1]-.05,loc[2]),(.28,.3,.28),"amber")
    for i in range(6):
        a=2*math.pi*i/6
        sphere(name+" organelle "+str(i+1),(loc[0]+math.cos(a)*.48,loc[1]-.08,loc[2]+math.sin(a)*.48),(.12,.1,.19),"green")

def make_leaf(name,loc,accent,angle=0):
    leaf=sphere(name+" blade",loc,(.62,.10,.25),accent)
    leaf.rotation_euler.y=angle
    line(name+" central vein",[(loc[0]-.52,loc[1]-.04,loc[2]),(loc[0],loc[1]-.05,loc[2]+.02),(loc[0]+.52,loc[1]-.04,loc[2])],"ivory",.018)
    for side in (-1,1):
        for j in range(3):
            x=loc[0]+(j-1)*.16
            line(name+" vein",[(x,loc[1]-.05,loc[2]),(x+side*.12,loc[1]-.05,loc[2]+side*.13)],"green",.012)
    return leaf

def make_circuit(name,loc,accent):
    cube(name+" substrate",loc,(1.25,.10,.92),"green",.035)
    for i in range(5):
        x=loc[0]-.48+i*.24
        line(name+" copper trace",[(x,loc[1]-.07,loc[2]-.36),(x,loc[1]-.07,loc[2]+.35)],"amber",.018)
    cube(name+" processor", (loc[0],loc[1]-.12,loc[2]),(.38,.12,.36),"metal",.035)
    for i in range(4):
        for side in (-1,1):
            x=loc[0]+side*.28
            z=loc[2]-.27+i*.18
            cube(name+" contact",(x,loc[1]-.08,z),(.09,.035,.055),"ivory",.008)

def make_vessel(name,loc,accent):
    cyl(name+" transparent vessel",loc,.43,1.15,"cyan")
    torus(name+" upper rim",(loc[0],loc[1],loc[2]+.57),.43,.035,"ivory")
    torus(name+" lower rim",(loc[0],loc[1],loc[2]-.57),.43,.035,"ivory")
    for i in range(5):
        z=loc[2]-.38+i*.18
        sphere(name+" fluid particle",(loc[0]+math.sin(i*1.7)*.18,loc[1]-.1,z),(.055,.055,.055),accent)

def make_building(name,loc,accent):
    cube(name+" foundation",(loc[0],loc[1],loc[2]-.42),(1.15,.48,.18),"metal",.025)
    cube(name+" main structure",loc,(.88,.38,.78),"ivory",.025)
    for i in range(4):
        x=loc[0]-.34+i*.22
        cube(name+" facade column",(x,loc[1]-.22,loc[2]),(.055,.10,.72),accent,.012)
    cone(name+" roof",(loc[0],loc[1],loc[2]+.56),.68,.42,accent)

def make_rock(name,loc,accent):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.58,location=loc)
    o=bpy.context.object; o.name=name+" faceted geology"; o.scale=(1,.62,.82)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    finish(o,accent)
    return o

def component(label,i,accent,scene_text,topic):
    t=label.lower()
    family=topic_family(topic+" "+scene_text+" "+label)
    # A real noun in the storyboard determines the model; topic family supplies context only.
    x=((i%3)-1)*.82
    z=((i//3)-.5)*.72
    loc=(x,0,z)
    if any(k in t for k in ["planet","moon","earth","mars","jupiter","saturn"]):
        make_planet(label,loc,.38,accent); return bpy.context.object
    if any(k in t for k in ["orbit","orbital path","ring system"]):
        return torus(label,loc,.62,.025,accent,(math.pi/2,0,0))
    if any(k in t for k in ["cell","nucleus","organelle"]):
        make_cell(label,loc,accent); return bpy.context.object
    if any(k in t for k in ["leaf","petal","frond"]):
        return make_leaf(label,loc,accent,(i%2-.5)*.6)
    if any(k in t for k in ["root","branch","vein","nerve","vascular"]):
        pts=[(x-.48,0,z-.42),(x-.18,0,z-.12),(x,0,z+.08),(x+.22,0,z+.34),(x+.5,0,z+.48)]
        return line(label,pts,accent,.035)
    if any(k in t for k in ["circuit board","motherboard","pcb","processor","microchip","chip"]):
        make_circuit(label,loc,accent); return bpy.context.object
    if any(k in t for k in ["vessel","tube","pipe","artery","vein","duct","canal"]):
        make_vessel(label,loc,accent); return bpy.context.object
    if any(k in t for k in ["building","tower","castle","temple","pyramid","monument","facade"]):
        make_building(label,loc,accent); return bpy.context.object
    if any(k in t for k in ["rock","mountain","crystal","mineral","meteor","asteroid"]):
        return make_rock(label,loc,accent)
    if any(k in t for k in ["gear","wheel","rotor","turbine","fan","sprocket"]):
        return gear(label,loc,.43,accent)
    if any(k in t for k in ["shaft","axle","rod","stem","piston","plunger"]):
        return cyl(label,loc,.13,1.0,accent,(0,math.pi/2,0))
    if any(k in t for k in ["heart","organ","brain","lung","muscle","fruit","flower"]):
        o=sphere(label,loc,(.48,.38,.56),"red" if any(k in t for k in ["heart","blood","muscle"]) else accent)
        for j in range(3):
            a=2*math.pi*j/3
            line(label+" branching detail",[(x,0,z),(x+math.cos(a)*.42,-.03,z+math.sin(a)*.42)],"red",.025)
        return o
    if any(k in t for k in ["sun","star","core","nucleus"]):
        return sphere(label,loc,(.5,.5,.5),"amber")
    if any(k in t for k in ["cloud","gas","steam","smoke","nebula"]):
        sphere(label+" volume A",(x-.16,0,z),(.35,.28,.32),"white")
        return sphere(label+" volume B",(x+.16,0,z+.12),(.32,.25,.29),accent)
    if any(k in t for k in ["water","ocean","wave","droplet","rain","ice"]):
        o=sphere(label,loc,(.4,.16,.32),"blue")
        o.scale=(.48,.18,.32)
        return o
    if any(k in t for k in ["atom","molecule","electron","chemical bond"]):
        sphere(label+" nucleus",loc,(.18,.18,.18),"amber")
        for j in range(3):
            a=j*math.pi/3
            torus(label+" electron orbit",loc,.4,.012,"cyan",(a,0,0))
            sphere(label+" electron",(x+math.cos(a)*.4,-.03,z+math.sin(a)*.4),(.07,.07,.07),"white")
        return bpy.context.object
    if any(k in t for k in ["layer","stratum","crust","mantle","core","cross section"]):
        return cube(label,loc,(1.0,.18,.24),accent,.025)
    if any(k in t for k in ["housing","case","shell","chassis","frame","structure"]):
        return cube(label,loc,(.9,.34,.68),accent,.07)
    # Family-specific fallback creates a coherent physical model, not repeated random primitives.
    if family=="life":
        return make_leaf(label,loc,accent,(i%2-.5)*.45)
    if family=="space":
        make_planet(label,loc,.32,accent); return bpy.context.object
    if family=="electronics":
        make_circuit(label,loc,accent); return bpy.context.object
    if family=="fluid":
        return make_vessel(label,loc,accent)
    if family=="earth":
        return make_rock(label,loc,accent)
    if family=="structure":
        make_building(label,loc,accent); return bpy.context.object
    if family=="mechanical":
        return gear(label,loc,.42,accent)
    shape=i%4
    if shape==0: return cube(label,loc,(.72,.32,.6),accent,.06)
    if shape==1: return cyl(label,loc,.28,.72,accent)
    if shape==2: return cone(label,loc,.38,.72,accent)
    return sphere(label,loc,(.38,.28,.34),accent)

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
        obj=component(label,j,accent_for(label),visual+" "+illustration+" "+narration,TOPIC)
    group=list(set(bpy.context.scene.objects)-before_objects)
    # Narrative-requested cutaways get a visible transparent technical shell around the model.
    cutaway_text=(visual+" "+illustration+" "+animation+" "+narration).lower()
    if any(k in cutaway_text for k in ["cutaway","cross-section","cross section","inside","internal","transparent","layers","beneath"]):
        if group:
            center=sum((o.location for o in group), Vector((0,0,0)))/len(group)
            shell=sphere("Narrative cutaway transparent shell",(center.x,center.y,center.z),(1.28,.035,1.28),"cyan")
            shell.name="Narrative cutaway wireframe shell"
            wire=shell.modifiers.new("Open transparent cutaway lines","WIREFRAME"); wire.thickness=.012
            group.append(shell)
    # Each scene gets a distinct physical arrangement and its own action.
    exploded=any(k in (visual+" "+illustration+" "+animation).lower() for k in ["explode","separate","apart","disassemble","reveal"])
    for j,obj in enumerate(group):
        base=obj.location.copy()
        obj.keyframe_insert(data_path="location",frame=start)
        obj.keyframe_insert(data_path="rotation_euler",frame=start)
        base_scale=obj.scale.copy()
        base_rotation=obj.rotation_euler.copy()
        motion_text=(visual+" "+illustration+" "+animation+" "+narration).lower()
        if exploded:
            direction=Vector((base.x,0,base.z))
            if direction.length < .1: direction=Vector((0,0,1))
            direction.normalize()
            obj.location += direction*.72
        elif any(k in motion_text for k in ["flow","rise","fall","launch","move","travel","expand"]):
            obj.location.z += .32 if j%2==0 else -.24
            obj.rotation_euler.y += .12
        elif any(k in motion_text for k in ["orbit","rotate","spin","turn","cycle","revolve"]):
            obj.rotation_euler.y += .72 if j%2==0 else -.72
            obj.rotation_euler.z += .24
        elif any(k in motion_text for k in ["pulse","beat","breathe","grow","shrink"]):
            obj.scale=base_scale*1.16
        else:
            obj.rotation_euler.z += (.24 if j%2 else -.24)
            obj.location.z += .10 if j%2==0 else -.08
        obj.keyframe_insert(data_path="location",frame=start+FPS*2)
        obj.keyframe_insert(data_path="rotation_euler",frame=start+FPS*2)
        obj.keyframe_insert(data_path="scale",frame=start+FPS*2)
        obj.location=base
        obj.rotation_euler=base_rotation
        obj.scale=base_scale
        obj.keyframe_insert(data_path="location",frame=end)
        obj.keyframe_insert(data_path="rotation_euler",frame=end)
        obj.keyframe_insert(data_path="scale",frame=end)
        for fr in (start,end):
            obj.hide_render=(fr!=start); obj.keyframe_insert(data_path="hide_render",frame=fr)
        # hide at previous scene boundary and show for its own shot
        if start>1:
            obj.hide_render=True; obj.keyframe_insert(data_path="hide_render",frame=start-1)
        scene_objects.append(obj)
    # Camera movement follows storyboard camera instruction, one deliberate axis per beat.
    cam_loc=[(4.8,-8.6,3.6),(5.4,-8.2,3.1),(4.2,-9.0,4.1),(5.0,-9.2,3.4)][idx%4]
    if "top" in camera_detail.lower(): cam_loc=(0,-9,8)
    elif "left" in camera_detail.lower(): cam_loc=(-7,-9,4)
    elif "right" in camera_detail.lower(): cam_loc=(7,-9,4)
    elif "orbit" in camera_detail.lower(): cam_loc=(5.8,-8.8,5.5)
    target=Vector((0,0,0))
    if idx==0:
        bpy.ops.object.camera_add(location=cam_loc); CAMERA=bpy.context.object; CAMERA.data.lens=55; bpy.context.scene.camera=CAMERA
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
scene.eevee.taa_render_samples=24
scene.eevee.use_gtao=True; scene.eevee.gtao_distance=2.2; scene.eevee.gtao_factor=1.45
scene.eevee.use_soft_shadows=True
scene.display.shading.background_type="WORLD"; scene.display.shading.background_color=(.008,.012,.02)
scene.world.color=(.008,.012,.02); scene.render.resolution_x=W; scene.render.resolution_y=H; scene.render.resolution_percentage=100
scene.render.fps=FPS; scene.frame_start=1; scene.frame_end=FPS*SECONDS; scene.render.image_settings.file_format="FFMPEG"
scene.render.ffmpeg.format="MPEG4"; scene.render.ffmpeg.codec="H264"; scene.render.ffmpeg.constant_rate_factor="MEDIUM"
scene.render.ffmpeg.ffmpeg_preset="REALTIME"; scene.render.filepath=OUT; scene.render.threads_mode="FIXED"; scene.render.threads=1
scene.render.use_compositing=False; scene.render.use_sequencer=False; scene.frame_set(1)
bpy.ops.render.render(animation=True)
print("TOPIC_CGI_RENDER_COMPLETE "+OUT,flush=True)
