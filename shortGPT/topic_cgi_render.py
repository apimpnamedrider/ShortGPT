"""Topic-aware procedural CGI renderer for Shorts Forge.

Builds different 3D subject families from the topic and scene storyboard.
No paid video API, external image service, or slideshow fallback is used.
"""
import bpy
import math
import json
import sys
from mathutils import Vector

def arg_value(flag, default=None):
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return args[args.index(flag) + 1] if flag in args and args.index(flag) + 1 < len(args) else default

TOPIC = arg_value("--topic", "science")
STORYBOARD_PATH = arg_value("--storyboard")
OUTPUT_PATH = arg_value("--output", "/tmp/shortsforge-topic.mp4")
FPS = int(arg_value("--fps", "12"))
SECONDS = int(arg_value("--seconds", "60"))
WIDTH = int(arg_value("--width", "540"))
HEIGHT = int(arg_value("--height", "960"))
with open(STORYBOARD_PATH, "r", encoding="utf-8") as f:
    STORY = json.load(f)
SCENES = STORY.get("scenes", [])

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for blocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    for block in list(blocks):
        if block.users == 0:
            blocks.remove(block)

def mat(name, color, metallic=0.0, rough=0.34):
    m = bpy.data.materials.new(name); m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (*color, 1)
        bs.inputs["Metallic"].default_value = metallic
        bs.inputs["Roughness"].default_value = rough
    return m

navy = mat("Deep midnight", (0.008,0.018,0.038), 0.12, 0.55)
blue = mat("Electric blue", (0.025,0.25,0.62), 0.35)
cyan = mat("Cyan highlight", (0.08,0.72,0.92), 0.2)
gold = mat("Warm accent", (0.95,0.42,0.08), 0.35)
white = mat("Porcelain", (0.72,0.82,0.9), 0.12)
green = mat("Living green", (0.08,0.42,0.19), 0.0, 0.5)
red = mat("Coral", (0.72,0.07,0.12), 0.0, 0.4)
dark = mat("Graphite", (0.025,0.045,0.075), 0.45)
objects = []

def finish(obj, material, bevel=0):
    obj.data.materials.append(material)
    if bevel and obj.type == "MESH":
        mod=obj.modifiers.new("Soft precision edges","BEVEL"); mod.width=bevel; mod.segments=2
    objects.append(obj); return obj

def cube(name, loc, scale, material, bevel=0.08):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o,material,bevel)

def sphere(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o,material)

def cylinder(name, loc, radius, depth, material, rotation=(0,0,0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth, location=loc, rotation=rotation)
    return finish(bpy.context.object,material,0.025)

def cone(name, loc, radius, depth, material):
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=radius, radius2=0.04, depth=depth, location=loc)
    return finish(bpy.context.object,material,0.025)

def torus(name, loc, major, minor, material, rotation=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=10,location=loc,major_radius=major,minor_radius=minor,rotation=rotation)
    return finish(bpy.context.object,material)

def curve_line(name, points, material, bevel=0.035):
    c=bpy.data.curves.new(name,"CURVE"); c.dimensions="3D"; c.bevel_depth=bevel; c.bevel_resolution=3
    s=c.splines.new("POLY"); s.points.add(len(points)-1)
    for p,co in zip(s.points,points): p.co=(*co,1)
    o=bpy.data.objects.new(name,c); bpy.context.collection.objects.link(o); return finish(o,material)

def build_space():
    sphere("Central star",(0,0,0),(0.82,0.82,0.82),gold)
    for i,(x,r,scale,material) in enumerate([(-2.5,0.5,.25,white),(-1.45,.78,.42,red),(1.45,1.0,.55,blue),(2.65,1.3,.34,cyan)]):
        torus("Orbital path %d"%i,(0,0,0),abs(x),.018,white,(math.pi/2,0,0))
        p=sphere("Planet %d"%i,(x,0.15,0),(scale,scale,scale),material)
        sphere("Planet core detail %d"%i,(x-scale*.25,-.18,scale*.35),(scale*.18,scale*.12,scale*.18),white)
    sphere("Distant moon",(2.15,-.25,.75),(.12,.12,.12),white)

def build_plant():
    cylinder("Plant stem",(0,0,0),.12,2.8,green)
    for i in range(6):
        z=-.9+i*.34
        leaf=sphere("Leaf %d"%i,((-.62 if i%2==0 else .62),0,z),(.72,.16,.22),green)
        leaf.rotation_euler.y=(-.42 if i%2==0 else .42)
    sphere("Flower centre",(0,0,1.55),(.25,.25,.25),gold)
    for i in range(8):
        a=2*math.pi*i/8
        sphere("Petal %d"%i,(.42*math.cos(a),.42*math.sin(a),1.55),(.28,.18,.17),red)
    for i in range(4):
        sphere("Root %d"%i,((i-1.5)*.22,0,-1.45),(.12,.12,.55),gold).rotation_euler.y=(i-1.5)*.18

def build_heart():
    sphere("Heart muscle",(0,0,0),(.88,.55,1.05),red)
    sphere("Left chamber",(-.38,-.04,.28),(.48,.48,.58),red)
    sphere("Right chamber",(.38,-.04,.28),(.48,.48,.58),gold)
    for i,x in enumerate([-.48,-.16,.18,.48]):
        cylinder("Major vessel %d"%i,(x,.02,1.05),.13,.95,blue if i%2 else red)
    for i in range(12):
        a=i*math.pi/6
        sphere("Blood cell %d"%i,(1.25*math.cos(a),.15,1.15*math.sin(a)),(.09,.07,.14),red)

def build_volcano():
    cone("Volcanic mountain",(0,0,-.05),1.65,2.8,dark)
    torus("Crater rim",(0,0,1.38),.28,.10,gold)
    cylinder("Lava vent",(0,0,1.25),.2,.55,red)
    for i in range(5):
        x=-.9+i*.45
        curve_line("Lava flow %d"%i,[(x, -.12,1.0),(x+.12,-.18,.45),(x+.3,-.2,-.5)],gold,.045)
    for i in range(7):
        sphere("Ejected rock %d"%i,((i-3)*.32,.2,1.7+(i%3)*.22),(.11,.11,.11),white)

def build_device():
    cube("Device body",(0,0,0),(2.25,.34,3.5),dark,.16)
    cube("Glass display",(0,-.19,.15),(1.95,.025,2.85),blue,.08)
    cube("Display glow",(0,-.215,.15),(1.72,.012,2.55),cyan,.04)
    cylinder("Camera lens",(.72,-.22,1.55),.12,.08,white,(math.pi/2,0,0))
    for i in range(4):
        cube("Circuit module %d"%i,((i-1.5)*.45,.35,-1.55),(.34,.25,.35),gold,.035)
    for i in range(5):
        curve_line("Circuit trace %d"%i,[((i-2)*.28,.25,-1.25),((i-2)*.28,.25,-.8),((i-2)*.1,.25,-.55)],cyan,.018)

def build_water():
    cube("Ocean",(0,0,-1.35),(5.5,3.8,.35),blue,.12)
    sphere("Sun",(-1.5,.15,1.8),(.48,.48,.48),gold)
    for i in range(4):
        sphere("Cloud %d"%i,(.3+i*.35,.15,1.25+(i%2)*.12),(.55,.3,.28),white)
    for i in range(9):
        x=-1.0+(i%3)*.75; z=.6-(i//3)*.38
        sphere("Rain drop %d"%i,(x,.1,z),(.055,.055,.16),cyan)
    for i in range(4):
        curve_line("Evaporation stream %d"%i,[(-1.5+i*.6,0,-1.0),(-1.4+i*.6,0,-.3),(-1.1+i*.6,0,.55)],cyan,.025)

def build_vehicle():
    cube("Vehicle chassis",(0,0,0),(3.6,1.2,.58),blue,.2)
    cube("Cabin",(0,.0,.65),(1.75,1.05,.78),white,.18)
    for x in [-1.25,1.25]:
        for y in [-.68,.68]:
            torus("Wheel",(x,y,-.42),.38,.14,dark,(math.pi/2,0,0))
            cylinder("Wheel hub",(x,y,-.42),.16,.08,gold,(math.pi/2,0,0))
    cube("Front light",(1.83,-.05,.1),(.08,.42,.16),gold,.03)

def build_dna():
    for i in range(45):
        t=i*.19; z=-1.7+i*.078
        x=math.cos(t)*.72; y=math.sin(t)*.72
        sphere("DNA strand A %02d"%i,(x,y,z),(.075,.075,.075),cyan)
        sphere("DNA strand B %02d"%i,(-x,-y,z),(.075,.075,.075),gold)
        if i%3==0: curve_line("DNA rung %02d"%i,[(x,y,z),(-x,-y,z)],white,.018)

def build_generic():
    sphere("Central subject core",(0,0,0),(.85,.85,.85),blue)
    for i in range(6):
        a=2*math.pi*i/6
        p=(1.45*math.cos(a),1.45*math.sin(a),.25*math.sin(a*2))
        sphere("Exploded subject component %d"%i,p,(.34,.34,.34),[cyan,gold,white,green,red,blue][i])
        curve_line("Energy path %d"%i,[(.25*math.cos(a),.25*math.sin(a),0),p],cyan,.018)
    torus("Subject field",(0,0,0),2.05,.025,white,(math.pi/2,0,0))

lower=TOPIC.lower()
if any(k in lower for k in ["planet","solar system","space","star","moon","universe","orbit"]): build_space()
elif any(k in lower for k in ["plant","tree","flower","fern","photosynthesis","seed","forest"]): build_plant()
elif any(k in lower for k in ["heart","blood","circulation","human body","anatomy"]): build_heart()
elif any(k in lower for k in ["volcano","earthquake","eruption","lava","geology"]): build_volcano()
elif any(k in lower for k in ["phone","computer","smartphone","chip","technology","circuit","processor"]): build_device()
elif any(k in lower for k in ["water","cloud","weather","rain","water cycle","ocean"]): build_water()
elif any(k in lower for k in ["car","vehicle","truck","bus","automobile"]): build_vehicle()
elif any(k in lower for k in ["dna","cell","genetic","molecule"]): build_dna()
else: build_generic()

# A dark studio floor, physically lit subject, and slow orbital camera move.
cube("Studio floor",(0,0,-2.35),(200,200,.12),navy,0)
bpy.ops.object.camera_add(location=(6.8,-9.8,5.3))
camera=bpy.context.object; camera.data.lens=48
camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat("-Z","Y").to_euler()
bpy.context.scene.camera=camera
for loc,power,color,size in [((1,-6,7),1500,(.62,.78,1),6),((-4,3,3),1800,(.15,.4,1),5),((4,2,-.2),850,(1,.36,.12),3)]:
    bpy.ops.object.light_add(type="AREA",location=loc)
    l=bpy.context.object; l.data.energy=power; l.data.color=color; l.data.shape="DISK"; l.data.size=size
    l.rotation_euler=(Vector((0,0,0))-l.location).to_track_quat("-Z","Y").to_euler()

# Animate each model part and camera across all 10 storyboard beats.
for idx,obj in enumerate(objects):
    obj.rotation_mode="XYZ"
    obj.keyframe_insert(data_path="location",frame=1)
    obj.keyframe_insert(data_path="rotation_euler",frame=1)
    obj.rotation_euler.z += (0.35 if idx%2 else -0.35)
    obj.keyframe_insert(data_path="rotation_euler",frame=FPS*SECONDS)
for frame in [1,FPS*6,FPS*12,FPS*18,FPS*24,FPS*30,FPS*36,FPS*42,FPS*48,FPS*54,FPS*60]:
    factor=(frame-1)/max(1,FPS*SECONDS-1)
    camera.location=(6.8-1.2*factor,-9.8+1.0*factor,5.3-.8*factor)
    camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.keyframe_insert(data_path="location",frame=frame)
    camera.keyframe_insert(data_path="rotation_euler",frame=frame)
for obj in bpy.context.scene.objects:
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation="LINEAR"

def progress(scene):
    frame=scene.frame_current
    if frame%24==0 or frame==scene.frame_end:
        print("FERN_PROGRESS %d %d"%(frame,scene.frame_end),flush=True)
bpy.app.handlers.frame_change_post.append(progress)

scene=bpy.context.scene
scene.render.engine="BLENDER_WORKBENCH"
scene.display.shading.light="STUDIO"
scene.display.shading.studio_light="paint.sl"
scene.display.shading.color_type="MATERIAL"
scene.display.shading.show_shadows=True
scene.display.shading.show_cavity=True
scene.display.shading.cavity_type="BOTH"
scene.display.shading.background_type="WORLD"
scene.display.shading.background_color=(.006,.012,.025)
scene.world.color=(.006,.012,.025)
scene.render.resolution_x=WIDTH; scene.render.resolution_y=HEIGHT; scene.render.resolution_percentage=100
scene.render.fps=FPS; scene.frame_start=1; scene.frame_end=FPS*SECONDS
scene.render.image_settings.file_format="FFMPEG"
scene.render.ffmpeg.format="MPEG4"; scene.render.ffmpeg.codec="H264"
scene.render.ffmpeg.constant_rate_factor="MEDIUM"; scene.render.ffmpeg.ffmpeg_preset="REALTIME"
scene.render.filepath=OUTPUT_PATH; scene.render.use_file_extension=True
scene.render.film_transparent=False; scene.render.image_settings.color_mode="RGB"
scene.render.threads_mode="FIXED"; scene.render.threads=1
scene.render.use_compositing=False; scene.render.use_sequencer=False
scene.frame_set(1)
bpy.ops.render.render(animation=True)
print("TOPIC_CGI_RENDER_COMPLETE "+OUTPUT_PATH,flush=True)
