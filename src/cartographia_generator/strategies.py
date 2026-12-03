from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Any

from .utils import clamp, random_point_ellipse, rng_for, vec_lerp


def primitive(kind: str, *, op: str = "union", **kwargs: Any) -> dict[str, Any]:
    return {"kind": kind, "op": op, **kwargs}


def curve(points: list[list[float]], radii: list[float] | float, *, op: str = "union", profile: str = "round") -> dict[str, Any]:
    radii_list = [float(radii)] if isinstance(radii, (int, float)) else [float(x) for x in radii]
    return {"kind": "curve", "op": op, "profile": profile, "points_mm": points, "radii_mm": radii_list}


@dataclass
class BaseStrategy:
    category: str = "base"

    def base_plan(self, recipe: dict[str, Any]) -> dict[str, Any]:
        return {
            "name": recipe["name"],
            "category": recipe["category"],
            "seed": int(recipe["seed"]),
            "bounds_mm": dict(recipe["bounds_mm"]),
            "instances": list(recipe.get("instances", [])),
            "primitives": [],
            "curves": [],
            "terrain": [],
            "surface": dict(recipe.get("surface", {})),
            "finish": dict(recipe["finish"]),
            "output": dict(recipe["output"]),
            "metadata": {"strategy": self.__class__.__name__},
        }

    def bounds(self, recipe: dict[str, Any]) -> tuple[float, float, float]:
        b = recipe["bounds_mm"]
        return float(b["width"]), float(b["depth"]), float(b["height"])

    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class RockFormationStrategy(BaseStrategy):
    category = "rock_formation"

    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan = self.base_plan(recipe)
        w, d, h = self.bounds(recipe)
        rules = recipe["rules"]
        rng = rng_for(recipe["seed"], "rock")
        main_count = int(rules.get("main_count", rng.randint(3, 5)))
        debris_count = int(rules.get("debris_count", rng.randint(5, 10)))
        verticality = clamp(float(rules.get("verticality", 0.35)), 0, 1)
        for i in range(main_count):
            x, y = random_point_ellipse(rng, w * 0.30, d * 0.30)
            sx = rng.uniform(w * 0.26, w * 0.46)
            sy = rng.uniform(d * 0.24, d * 0.42)
            sz = rng.uniform(h * 0.30, h * (0.52 + 0.25 * verticality))
            z = max(sz * 0.40, rng.uniform(h * 0.16, h * 0.34))
            plan["primitives"].append(primitive(
                "ellipsoid", center_mm=[x, y, z], size_mm=[sx, sy, sz],
                rotation_deg=[rng.uniform(-10, 10), rng.uniform(-12, 12), rng.uniform(0, 360)],
                seed=i,
            ))
        for i in range(debris_count):
            x, y = random_point_ellipse(rng, w * 0.43, d * 0.43)
            s = rng.uniform(2.0, min(w, d) * 0.16)
            plan["primitives"].append(primitive(
                "ellipsoid", center_mm=[x, y, rng.uniform(0.5, s * 0.45)],
                size_mm=[s * rng.uniform(0.8, 1.3), s * rng.uniform(0.7, 1.1), s * rng.uniform(0.45, 0.8)],
                rotation_deg=[rng.uniform(-20, 20), rng.uniform(-20, 20), rng.uniform(0, 360)], seed=100+i,
            ))
        crack_count = int(rules.get("crack_count", 2))
        for i in range(crack_count):
            x, y = random_point_ellipse(rng, w * 0.25, d * 0.25)
            a = [x-rng.uniform(2, 5), y-rng.uniform(1, 3), h * rng.uniform(0.20, 0.45)]
            b = [x+rng.uniform(2, 5), y+rng.uniform(1, 3), h * rng.uniform(0.08, 0.30)]
            plan["curves"].append(curve([a, b], rng.uniform(0.25, 0.55), op="difference"))
        plan["surface"].setdefault("strata_amplitude_mm", float(rules.get("strata_mm", 0.18)))
        plan["surface"].setdefault("strata_spacing_mm", float(rules.get("strata_spacing_mm", 1.4)))
        return plan


class TempleRuinsStrategy(BaseStrategy):
    category = "temple_ruins"

    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan = self.base_plan(recipe)
        w, d, h = self.bounds(recipe)
        rules = recipe["rules"]
        rng = rng_for(recipe["seed"], "temple")
        slab_t = float(rules.get("slab_thickness_mm", 1.2))
        tile = float(rules.get("tile_size_mm", min(w, d) / 4.5))
        # Suelo modular roto.
        for ix in range(-2, 3):
            for iy in range(-2, 3):
                if rng.random() < 0.23:
                    continue
                x, y = ix * tile * 0.92, iy * tile * 0.92
                if abs(x) > w * .44 or abs(y) > d * .44:
                    continue
                plan["primitives"].append(primitive(
                    "box", center_mm=[x+rng.uniform(-.25,.25), y+rng.uniform(-.25,.25), slab_t/2],
                    size_mm=[tile*rng.uniform(.84,1.02), tile*rng.uniform(.84,1.02), slab_t],
                    rotation_deg=[rng.uniform(-2,2), rng.uniform(-2,2), rng.uniform(-5,5)]))
        # Elemento heroico: columna rota o muro.
        hero = str(rules.get("hero", "column"))
        if hero == "wall":
            plan["primitives"].append(primitive("box", center_mm=[-w*.18, 0, h*.32], size_mm=[w*.18, d*.65, h*.64], rotation_deg=[0, rng.uniform(-9,9), rng.uniform(-20,20)]))
            for i in range(3):
                plan["primitives"].append(primitive("sphere", op="difference", center_mm=[-w*.13+rng.uniform(-2,2), rng.uniform(-d*.25,d*.25), h*rng.uniform(.18,.58)], radius_mm=rng.uniform(1.5,3.2)))
        else:
            radius = min(w,d) * .12
            segments = int(rules.get("column_segments", 3))
            z = slab_t
            for i in range(segments):
                seg_h = h * rng.uniform(.13,.20)
                plan["primitives"].append(primitive("cylinder", center_mm=[-w*.16+rng.uniform(-1,1), d*.06+rng.uniform(-1,1), z+seg_h/2], radius_mm=radius*rng.uniform(.84,1.0), height_mm=seg_h, sections=12, rotation_deg=[rng.uniform(-8,8),rng.uniform(-8,8),rng.uniform(0,20)]))
                z += seg_h * .88
            plan["primitives"].append(primitive("box", center_mm=[-w*.16,d*.06,z], size_mm=[radius*2.6,radius*2.6,1.5], rotation_deg=[rng.uniform(-8,8),rng.uniform(-8,8),rng.uniform(0,25)]))
        rubble_count = int(rules.get("rubble_count", 12))
        for i in range(rubble_count):
            x, y = random_point_ellipse(rng, w*.43, d*.43)
            s = rng.uniform(1.2, 4.5)
            plan["primitives"].append(primitive("box", center_mm=[x,y,rng.uniform(.3,s*.45)], size_mm=[s*rng.uniform(.6,1.4),s*rng.uniform(.5,1.2),s*rng.uniform(.35,.8)], rotation_deg=[rng.uniform(0,45),rng.uniform(0,45),rng.uniform(0,360)]))
        plan["surface"].setdefault("edge_damage_mm", .18)
        return plan


class TerrainStrategy(BaseStrategy):
    category = "terrain"

    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan = self.base_plan(recipe)
        w, d, h = self.bounds(recipe)
        rules = recipe["rules"]
        style = str(rules.get("style", "rocky"))
        amplitude = float(rules.get("amplitude_mm", min(2.5, h*.35)))
        plan["terrain"].append({
            "kind": "heightfield", "style": style, "seed": int(recipe["seed"]),
            "size_mm": [w, d], "base_mm": float(recipe["finish"].get("base_thickness_mm", .8)),
            "amplitude_mm": amplitude, "feature_mm": float(rules.get("feature_mm", 5.5)),
            "resolution_mm": float(rules.get("resolution_mm", max(.45, recipe["finish"]["voxel_mm"])))
        })
        rng = rng_for(recipe["seed"], "terrain-cracks")
        if "crack" in style or style in {"desert", "volcanic"}:
            for i in range(int(rules.get("crack_count", 6))):
                x, y = random_point_ellipse(rng, w*.42, d*.42)
                angle = rng.uniform(0, math.tau)
                length = rng.uniform(4, min(w,d)*.45)
                points = []
                for j in range(4):
                    t = j/3
                    points.append([x+math.cos(angle)*length*(t-.5)+rng.uniform(-.7,.7), y+math.sin(angle)*length*(t-.5)+rng.uniform(-.7,.7), amplitude*.65])
                plan["curves"].append(curve(points, rng.uniform(.22,.50), op="difference"))
        if style in {"paving", "temple_floor"}:
            tile = float(rules.get("tile_size_mm", 6.0))
            for ix in range(int(w//tile)+1):
                x = -w/2 + tile/2 + ix*tile
                if x > w/2: continue
                plan["curves"].append(curve([[x,-d/2,amplitude],[x,d/2,amplitude]], .18, op="difference"))
            for iy in range(int(d//tile)+1):
                y = -d/2 + tile/2 + iy*tile
                if y > d/2: continue
                plan["curves"].append(curve([[-w/2,y,amplitude],[w/2,y,amplitude]], .18, op="difference"))
        return plan


def _branch_graph(seed: int, *, roots: bool, width: float, depth: float, height: float, main: int, depth_levels: int, radius: float) -> list[dict[str, Any]]:
    rng = rng_for(seed, "branch")
    curves: list[dict[str, Any]] = []
    origin = [0.0, 0.0, radius*.7 if roots else radius]
    for branch in range(main):
        angle = math.tau * branch / max(1, main) + rng.uniform(-.35,.35)
        length = rng.uniform(min(width,depth)*.28, min(width,depth)*.48)
        points = [origin]
        for s in range(1, 6):
            t=s/5
            z = radius*.55 + (rng.uniform(-.25,.25) if roots else height*t*rng.uniform(.5,.9))
            if roots: z = max(radius*.3, z + math.sin(t*math.pi)*rng.uniform(.3,1.2))
            points.append([math.cos(angle)*length*t+rng.uniform(-.7,.7), math.sin(angle)*length*t+rng.uniform(-.7,.7), z])
        radii=[radius*(1-t*.72) for t in [i/5 for i in range(6)]]
        curves.append(curve(points,radii))
        frontier=[(points[-2], points[-1], radii[-2])]
        for level in range(depth_levels):
            next_frontier=[]
            for parent_a,parent_b,parent_r in frontier:
                for child in range(rng.randint(1,2)):
                    base=vec_lerp(parent_a,parent_b,rng.uniform(.35,.85))
                    c_angle=angle+rng.uniform(-1.1,1.1)
                    c_len=length*(.28**(level+1))*rng.uniform(.8,1.4)
                    end=[base[0]+math.cos(c_angle)*c_len, base[1]+math.sin(c_angle)*c_len, max(parent_r*.4, base[2]+(rng.uniform(-.5,.4) if roots else rng.uniform(1.0,3.0)))]
                    cr=max(.28,parent_r*.62)
                    curves.append(curve([base,end],[parent_r*.82,cr]))
                    next_frontier.append((base,end,cr))
            frontier=next_frontier
    return curves


class RootsStrategy(BaseStrategy):
    category = "roots"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]
        radius=float(rules.get("radius_mm",1.25))
        plan["curves"].extend(_branch_graph(recipe["seed"], roots=True,width=w,depth=d,height=h,main=int(rules.get("main_branches",5)),depth_levels=int(rules.get("branch_depth",2)),radius=radius))
        plan["primitives"].append(primitive("ellipsoid",center_mm=[0,0,radius*.7],size_mm=[w*.24,d*.22,radius*1.8],rotation_deg=[0,0,0]))
        return plan


class FungiStrategy(BaseStrategy):
    category = "fungi"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]; rng=rng_for(recipe["seed"],"fungi")
        count=int(rules.get("count",6))
        for i in range(count):
            x,y=random_point_ellipse(rng,w*.38,d*.38)
            stem_h=rng.uniform(h*.22,h*.65); stem_r=max(.55,rng.uniform(.55,1.25))
            lean=[rng.uniform(-1.2,1.2),rng.uniform(-1.2,1.2),stem_h]
            plan["curves"].append(curve([[x,y,.4],[x+lean[0]*.45,y+lean[1]*.45,stem_h*.5],[x+lean[0],y+lean[1],stem_h]],[stem_r,stem_r*.8,stem_r*.62]))
            cap_r=rng.uniform(2.0,4.5); cap_h=rng.uniform(.8,2.0)
            plan["primitives"].append(primitive("ellipsoid",center_mm=[x+lean[0],y+lean[1],stem_h+cap_h*.15],size_mm=[cap_r*2,cap_r*2*rng.uniform(.8,1.05),cap_h],rotation_deg=[rng.uniform(-12,12),rng.uniform(-12,12),rng.uniform(0,360)]))
        plan["terrain"].append({"kind":"heightfield","style":"forest","seed":recipe["seed"]+17,"size_mm":[w,d],"base_mm":.8,"amplitude_mm":.8,"feature_mm":4.0,"resolution_mm":max(.5,recipe["finish"]["voxel_mm"])})
        return plan


class PlantsStrategy(BaseStrategy):
    category = "plants"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]; rng=rng_for(recipe["seed"],"plants")
        clusters=int(rules.get("clusters",3)); leaves=int(rules.get("leaves_per_cluster",7))
        for c in range(clusters):
            cx,cy=random_point_ellipse(rng,w*.30,d*.30)
            for i in range(leaves):
                ang=math.tau*i/leaves+rng.uniform(-.25,.25)
                length=rng.uniform(4.5,min(h,w*.38))
                width=rng.uniform(1.2,2.6)
                thick=max(.9,float(rules.get("min_leaf_thickness_mm",.9)))
                lift=rng.uniform(.18,.34)*length
                center=[cx+math.cos(ang)*length*.30,cy+math.sin(ang)*length*.30,.8+lift]
                plan["curves"].append(curve([[cx,cy,.45],[center[0]*.72+cx*.28,center[1]*.72+cy*.28,max(.7,center[2]*.62)]],[.62,.48]))
                plan["primitives"].append(primitive("leaf",center_mm=center,size_mm=[length,width,thick],rotation_deg=[rng.uniform(-8,8),-rng.uniform(20,42),math.degrees(ang)]))
            plan["primitives"].append(primitive("sphere",center_mm=[cx,cy,.8],radius_mm=1.2))
        plan["terrain"].append({"kind":"heightfield","style":"soil","seed":recipe["seed"]+23,"size_mm":[w,d],"base_mm":.8,"amplitude_mm":.55,"feature_mm":3.5,"resolution_mm":max(.5,recipe["finish"]["voxel_mm"])})
        return plan


class CactusStrategy(BaseStrategy):
    category = "cactus"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]; rng=rng_for(recipe["seed"],"cactus")
        count=int(rules.get("count",3))
        for i in range(count):
            x,y=random_point_ellipse(rng,w*.28,d*.28); height=rng.uniform(h*.38,h*.78); r=rng.uniform(1.5,2.7)
            plan["curves"].append(curve([[x,y,.5],[x+rng.uniform(-.5,.5),y+rng.uniform(-.5,.5),height]],[r,r*.78]))
            arms=rng.randint(0,2)
            for a in range(arms):
                z=height*rng.uniform(.35,.7); side=-1 if a%2 else 1; dx=side*rng.uniform(2.5,4.5)
                plan["curves"].append(curve([[x,y,z],[x+dx*.55,y+rng.uniform(-1,1),z+rng.uniform(-.5,.5)],[x+dx,y+rng.uniform(-1,1),z+rng.uniform(2.0,4.5)]],[r*.75,r*.62,r*.5]))
        plan["terrain"].append({"kind":"heightfield","style":"desert","seed":recipe["seed"]+29,"size_mm":[w,d],"base_mm":.8,"amplitude_mm":.7,"feature_mm":5.5,"resolution_mm":max(.5,recipe["finish"]["voxel_mm"])})
        plan["surface"].setdefault("vertical_ribs",.10)
        return plan


class CoralStrategy(BaseStrategy):
    category = "coral"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]
        plan["curves"].extend(_branch_graph(recipe["seed"],roots=False,width=w,depth=d,height=h*.8,main=int(rules.get("main_branches",5)),depth_levels=int(rules.get("branch_depth",3)),radius=float(rules.get("radius_mm",1.15))))
        plan["primitives"].append(primitive("ellipsoid",center_mm=[0,0,1.2],size_mm=[w*.34,d*.32,2.4],rotation_deg=[0,0,0]))
        plan["surface"].setdefault("medium_detail_mm",.10)
        return plan


class BonesStrategy(BaseStrategy):
    category = "bones"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]; rng=rng_for(recipe["seed"],"bones")
        count=int(rules.get("long_bones",5))
        for i in range(count):
            x,y=random_point_ellipse(rng,w*.34,d*.34); ang=rng.uniform(0,math.tau); length=rng.uniform(5.0,min(w,d)*.36); r=rng.uniform(.45,.75)
            a=[x-math.cos(ang)*length/2,y-math.sin(ang)*length/2,r*.7]; b=[x+math.cos(ang)*length/2,y+math.sin(ang)*length/2,r*.7+rng.uniform(-.3,.3)]
            plan["curves"].append(curve([a,b],[r,r*.8]))
            plan["primitives"].append(primitive("sphere",center_mm=a,radius_mm=r*1.45)); plan["primitives"].append(primitive("sphere",center_mm=b,radius_mm=r*1.35))
        if bool(rules.get("skull",True)):
            cx,cy=random_point_ellipse(rng,w*.20,d*.20)
            plan["primitives"].append(primitive("ellipsoid",center_mm=[cx,cy,2.5],size_mm=[5.8,4.8,4.6],rotation_deg=[rng.uniform(-10,10),rng.uniform(-10,10),rng.uniform(0,360)]))
            for sx in (-1,1):
                plan["primitives"].append(primitive("sphere",op="difference",center_mm=[cx+sx*1.35,cy-1.6,2.9],radius_mm=.75))
        plan["terrain"].append({"kind":"heightfield","style":"soil","seed":recipe["seed"]+37,"size_mm":[w,d],"base_mm":.8,"amplitude_mm":.5,"feature_mm":4.5,"resolution_mm":max(.5,recipe["finish"]["voxel_mm"])})
        return plan


class CrystalsStrategy(BaseStrategy):
    category = "crystals"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]; rng=rng_for(recipe["seed"],"crystals")
        count=int(rules.get("count",8)); dominant=rng.uniform(0,360)
        for i in range(count):
            x,y=random_point_ellipse(rng,w*.30,d*.30); height=rng.uniform(h*.22,h*.78)*(1.25 if i==0 else 1); radius=rng.uniform(1.1,3.0)
            plan["primitives"].append(primitive("crystal",center_mm=[x,y,height*.48],radius_mm=radius,height_mm=height,tip_ratio=rng.uniform(.18,.32),sections=rng.choice([5,6,7]),rotation_deg=[rng.uniform(-18,18),rng.uniform(-18,18),dominant+rng.uniform(-40,40)]))
        plan["primitives"].append(primitive("ellipsoid",center_mm=[0,0,1.0],size_mm=[w*.42,d*.40,2.0],rotation_deg=[0,0,0]))
        plan["surface"].setdefault("medium_detail_mm",.04)
        return plan


class IndustrialStrategy(BaseStrategy):
    category = "industrial"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]; rng=rng_for(recipe["seed"],"industrial")
        plan["primitives"].append(primitive("box",center_mm=[0,0,.6],size_mm=[w*.85,d*.78,1.2],rotation_deg=[0,0,rng.uniform(-4,4)]))
        nodes=[]
        for i in range(int(rules.get("nodes",5))):
            x,y=random_point_ellipse(rng,w*.34,d*.34); z=rng.uniform(1.5,h*.48); nodes.append([x,y,z])
            if rng.random()<.7: plan["primitives"].append(primitive("box",center_mm=[x,y,z],size_mm=[rng.uniform(2,5),rng.uniform(2,5),rng.uniform(2,6)],rotation_deg=[0,0,rng.uniform(0,360)]))
        for i in range(len(nodes)-1):
            a=nodes[i]; b=nodes[i+1]; mid=[b[0],a[1],max(a[2],b[2])]
            plan["curves"].append(curve([a,mid,b],rng.uniform(.55,1.15)))
        if nodes:
            plan["primitives"].append(primitive("torus",center_mm=nodes[-1],major_radius_mm=2.1,minor_radius_mm=.45,rotation_deg=[90,0,rng.uniform(0,360)]))
        for i in range(int(rules.get("debris",8))):
            x,y=random_point_ellipse(rng,w*.42,d*.42); s=rng.uniform(.8,2.6)
            plan["primitives"].append(primitive("box",center_mm=[x,y,.4],size_mm=[s*1.8,s,s*.6],rotation_deg=[rng.uniform(0,35),rng.uniform(0,35),rng.uniform(0,360)]))
        return plan


class AlienOrganicStrategy(BaseStrategy):
    category = "alien_organic"
    def build(self, recipe: dict[str, Any]) -> dict[str, Any]:
        plan=self.base_plan(recipe); w,d,h=self.bounds(recipe); rules=recipe["rules"]; rng=rng_for(recipe["seed"],"alien")
        for i in range(int(rules.get("blobs",5))):
            x,y=random_point_ellipse(rng,w*.30,d*.30); sx=rng.uniform(3,8); sy=rng.uniform(3,8); sz=rng.uniform(2,7)
            plan["primitives"].append(primitive("ellipsoid",center_mm=[x,y,sz*.42],size_mm=[sx,sy,sz],rotation_deg=[rng.uniform(-15,15),rng.uniform(-15,15),rng.uniform(0,360)]))
        for i in range(int(rules.get("tentacles",5))):
            x,y=random_point_ellipse(rng,w*.20,d*.20); ang=rng.uniform(0,math.tau); length=rng.uniform(5,min(w,d)*.42)
            pts=[[x,y,.8]]
            for j in range(1,5):
                t=j/4; pts.append([x+math.cos(ang)*length*t+rng.uniform(-1,1),y+math.sin(ang)*length*t+rng.uniform(-1,1),.8+math.sin(t*math.pi)*rng.uniform(1,4)])
            plan["curves"].append(curve(pts,[1.15,1.0,.8,.58,.36]))
        for i in range(int(rules.get("eggs",3))):
            x,y=random_point_ellipse(rng,w*.30,d*.30); sz=rng.uniform(3.5,6.5)
            plan["primitives"].append(primitive("ellipsoid",center_mm=[x,y,sz*.42],size_mm=[sz*.62,sz*.62,sz],rotation_deg=[rng.uniform(-12,12),rng.uniform(-12,12),rng.uniform(0,360)]))
        for i in range(int(rules.get("pores",8))):
            x,y=random_point_ellipse(rng,w*.26,d*.26); plan["primitives"].append(primitive("sphere",op="difference",center_mm=[x,y,rng.uniform(1,4)],radius_mm=rng.uniform(.3,.8)))
        plan["surface"].setdefault("medium_detail_mm",.16)
        return plan


STRATEGIES = {
    "rock_formation": RockFormationStrategy,
    "temple_ruins": TempleRuinsStrategy,
    "terrain": TerrainStrategy,
    "roots": RootsStrategy,
    "fungi": FungiStrategy,
    "plants": PlantsStrategy,
    "cactus": CactusStrategy,
    "coral": CoralStrategy,
    "bones": BonesStrategy,
    "crystals": CrystalsStrategy,
    "industrial": IndustrialStrategy,
    "alien_organic": AlienOrganicStrategy,
}
