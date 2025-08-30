#!/usr/bin/env python3
import tkinter as tk
import math, time

# ----------------------------- Config ---------------------------------
WIDTH, HEIGHT = 900, 600
FPS = 60
DT = 1.0/FPS
COURSE_MARGIN = 40
BALL_RADIUS = 8
HOLE_RADIUS = 14
FRICTION = 0.992
STOP_SPEED = 8e-2
BOUNCE_DAMPING = 0.85
MAX_SHOT_SPEED = 22.0
AIM_LINE_MAX = 160

BG_COLOR = "#1e7a2f"
BORDER_COLOR = "#0d3e15"
BALL_COLOR = "white"
AIM_COLOR = "#eeeeee"
TEXT_COLOR = "white"
OBSTACLE_COLOR = "#145a24"
HOLE_RING_COLOR = "#111111"

PARS = [3,4,5]

# ----------------------------- Levels ---------------------------------
def build_levels():
    levels=[]
    levels.append(dict(
        tee=(COURSE_MARGIN+60, HEIGHT//2),
        hole=(WIDTH-COURSE_MARGIN-60, HEIGHT//2),
        obstacles=[(WIDTH//2-40, HEIGHT//2-100, WIDTH//2+40, HEIGHT//2+100)]
    ))
    levels.append(dict(
        tee=(COURSE_MARGIN+50, HEIGHT-COURSE_MARGIN-70),
        hole=(WIDTH-COURSE_MARGIN-70, COURSE_MARGIN+70),
        obstacles=[
            (WIDTH//3-30, COURSE_MARGIN+50, WIDTH//3+30, HEIGHT-COURSE_MARGIN-50),
            (2*WIDTH//3-30, COURSE_MARGIN+120, 2*WIDTH//3+30, HEIGHT-COURSE_MARGIN-120),
        ]
    ))
    levels.append(dict(
        tee=(COURSE_MARGIN+50, COURSE_MARGIN+60),
        hole=(WIDTH-COURSE_MARGIN-60, HEIGHT-COURSE_MARGIN-60),
        obstacles=[
            (WIDTH//4-20, COURSE_MARGIN+100, WIDTH//4+120, COURSE_MARGIN+160),
            (WIDTH//2-140, HEIGHT//2-20, WIDTH//2+20, HEIGHT//2+40),
            (3*WIDTH//4-80, HEIGHT-COURSE_MARGIN-180, 3*WIDTH//4+20, HEIGHT-COURSE_MARGIN-120),
        ]
    ))
    return levels

LEVELS=build_levels()

# ----------------------------- Utils ---------------------------------
def length(x,y): return math.hypot(x,y)
def normalize(x,y): 
    l=length(x,y)
    return (0,0) if l==0 else (x/l,y/l)
def clamp(v,lo,hi): return max(lo,min(hi,v))
def circle_rect_overlap(cx,cy,r,x1,y1,x2,y2):
    closest_x=clamp(cx,x1,x2); closest_y=clamp(cy,y1,y2)
    dx,dy=cx-closest_x,cy-closest_y
    return dx*dx+dy*dy<=r*r
def resolve_circle_rect(cx,cy,vx,vy,r,rx1,ry1,rx2,ry2):
    overlap_x=min(abs((cx+r)-rx1), abs(rx2-(cx-r)))
    overlap_y=min(abs((cy+r)-ry1), abs(ry2-(cy-r)))
    if overlap_x<overlap_y:
        if cx<(rx1+rx2)/2: cx=rx1-r; vx=-abs(vx)*BOUNCE_DAMPING
        else: cx=rx2+r; vx=abs(vx)*BOUNCE_DAMPING
    else:
        if cy<(ry1+ry2)/2: cy=ry1-r; vy=-abs(vy)*BOUNCE_DAMPING
        else: cy=ry2+r; vy=abs(vy)*BOUNCE_DAMPING
    return cx,cy,vx,vy

# ----------------------------- Game ---------------------------------
class MiniGolf(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Mini Golf")
        self.resizable(False,False)

        self.canvas=tk.Canvas(self,width=WIDTH,height=HEIGHT,bg=BG_COLOR,highlightthickness=0)
        self.canvas.pack()

        # start screen first
        self.show_start_screen()

        self.running=True

    # ---------- Start Screen ----------
    def show_start_screen(self):
        self.canvas.delete("all")
        self.canvas.create_text(WIDTH//2, HEIGHT//3, text="Mini Golf",
                                fill="white", font=("Segoe UI", 48, "bold"))
        play_btn=tk.Button(self,text="Play",font=("Segoe UI",20,"bold"),
                           command=self.start_game,bg="white")
        self.canvas.create_window(WIDTH//2, HEIGHT//2, window=play_btn, width=160,height=60)

    def start_game(self):
        # init game state
        self.level_index=0
        self.strokes=0
        self.total_strokes=[0]*len(LEVELS)
        self.ball_x=self.ball_y=0.0
        self.vx=self.vy=0.0
        self.moving=False
        self.aiming=False
        self.aim_line=None
        self.hud_text=None

        # controls
        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.bind("<space>", lambda e:self.reset_ball())
        self.protocol("WM_DELETE_WINDOW", self.quit_game)

        self.load_level(self.level_index)
        self.tick()

    # ---------- Level Setup ----------
    def load_level(self,idx):
        self.canvas.delete("all")
        lvl=LEVELS[idx]
        self.canvas.create_rectangle(COURSE_MARGIN,COURSE_MARGIN,
                                     WIDTH-COURSE_MARGIN,HEIGHT-COURSE_MARGIN,
                                     outline=BORDER_COLOR,width=6)
        self.obstacles=[]
        for (x1,y1,x2,y2) in lvl["obstacles"]:
            self.canvas.create_rectangle(x1,y1,x2,y2,fill=OBSTACLE_COLOR,width=0)
            self.obstacles.append((x1,y1,x2,y2))
        self.hole=lvl["hole"]
        hx,hy=self.hole
        self.canvas.create_oval(hx-HOLE_RADIUS,hy-HOLE_RADIUS,
                                hx+HOLE_RADIUS,hy+HOLE_RADIUS,fill="#0a0a0a",width=0)
        self.ball_x,self.ball_y=lvl["tee"]
        self.ball_id=self.canvas.create_oval(self.ball_x-BALL_RADIUS,self.ball_y-BALL_RADIUS,
                                             self.ball_x+BALL_RADIUS,self.ball_y+BALL_RADIUS,
                                             fill=BALL_COLOR,width=1,outline="#d0d0d0")
        self.draw_hud()

    def draw_hud(self):
        if self.hud_text: self.canvas.delete(self.hud_text)
        text=f"Hole {self.level_index+1}/{len(LEVELS)}  Par:{PARS[self.level_index]}  Strokes:{self.strokes}"
        self.hud_text=self.canvas.create_text(COURSE_MARGIN,10,anchor="nw",
                                              text=text,fill=TEXT_COLOR,font=("Segoe UI",14,"bold"))

    # ---------- Controls ----------
    def on_mouse_down(self,e):
        if self.moving: return
        dx,dy=e.x-self.ball_x,e.y-self.ball_y
        if dx*dx+dy*dy<=(BALL_RADIUS+12)**2:
            self.aiming=True
            self.update_aim_line(e.x,e.y)
    def on_mouse_move(self,e):
        if self.aiming: self.update_aim_line(e.x,e.y)
    def on_mouse_up(self,e):
        if not self.aiming: return
        self.aiming=False
        if self.aim_line: self.canvas.delete(self.aim_line)
        dx,dy=self.ball_x-e.x,self.ball_y-e.y
        drag=length(dx,dy)
        if drag<4: return
        ux,uy=normalize(dx,dy)
        k=min(drag,AIM_LINE_MAX)/AIM_LINE_MAX
        speed=MAX_SHOT_SPEED*k
        self.vx,self.vy=ux*speed,uy*speed
        self.moving=True
        self.strokes+=1
        self.draw_hud()
    def update_aim_line(self,mx,my):
        if self.aim_line: self.canvas.delete(self.aim_line)
        dx,dy=self.ball_x-mx,self.ball_y-my
        dist=min(length(dx,dy),AIM_LINE_MAX)
        ux,uy=normalize(dx,dy)
        ex,ey=self.ball_x+ux*dist,self.ball_y+uy*dist
        self.aim_line=self.canvas.create_line(self.ball_x,self.ball_y,ex,ey,
                                              fill=AIM_COLOR,width=3,arrow=tk.LAST)

    # ---------- Loop ----------
    def tick(self):
        if not self.running: return
        if self.moving: self.physics_step(DT)
        self.after(int(1000/FPS),self.tick)
    def physics_step(self,dt):
        self.ball_x+=self.vx; self.ball_y+=self.vy
        self.vx*=FRICTION; self.vy*=FRICTION
        for (x1,y1,x2,y2) in self.obstacles:
            if circle_rect_overlap(self.ball_x,self.ball_y,BALL_RADIUS,x1,y1,x2,y2):
                self.ball_x,self.ball_y,self.vx,self.vy=resolve_circle_rect(
                    self.ball_x,self.ball_y,self.vx,self.vy,BALL_RADIUS,x1,y1,x2,y2)
        self.canvas.coords(self.ball_id,self.ball_x-BALL_RADIUS,self.ball_y-BALL_RADIUS,
                           self.ball_x+BALL_RADIUS,self.ball_y+BALL_RADIUS)
        hx,hy=self.hole
        if length(self.ball_x-hx,self.ball_y-hy)<HOLE_RADIUS and length(self.vx,self.vy)<2:
            self.moving=False
            self.total_strokes[self.level_index]=self.strokes
            self.level_index+=1
            if self.level_index<len(LEVELS):
                self.strokes=0; self.load_level(self.level_index)
            else:
                self.quit_game()
        if length(self.vx,self.vy)<STOP_SPEED: self.moving=False

    def reset_ball(self):
        lvl=LEVELS[self.level_index]
        self.ball_x,self.ball_y=lvl["tee"]
        self.vx=self.vy=0; self.moving=False
        self.strokes+=1; self.draw_hud()
        self.canvas.coords(self.ball_id,self.ball_x-BALL_RADIUS,self.ball_y-BALL_RADIUS,
                           self.ball_x+BALL_RADIUS,self.ball_y+BALL_RADIUS)

    def quit_game(self):
        self.running=False
        self.destroy()

# ----------------------------- Run ---------------------------------
if __name__=="__main__":
    MiniGolf().mainloop()
