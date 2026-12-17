import math, os, random, struct, wave
from kivy.app import App
from kivy.clock import Clock 
from kivy.core.audio import SoundLoader
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Ellipse, Line, Mesh, Rectangle
from kivy.graphics.tesselator import Tesselator
from kivy.uix.widget import Widget 

# Map points use a 100 x 60 grid, y going up
LANDS = {
    "North America": [3,48,10,54,22,55,33,50,29,45,31,41,25,36,23,31,20,33,14,38,9,45],
    "South America": [25,29,31,30,40,24,37,17,32,11,29,4,27,8,28,17,23,24],
    "Africa": [44,35,52,38,59,36,61,31,66,30,60,22,58,14,53,9,50,18,49,25,43,28],
    "Eurasia": [45,41,44,45,50,48,52,55,58,51,70,56,86,54,97,50,91,45,88,38,83,35,
                80,27,77,33,72,27,69,35,62,33,59,40,53,42,49,39],
    "Australia": [78,17,84,20,87,18,89,22,95,14,91,7,85,10,79,9],
}
TIME_LIMIT = 75


def inside(x, y, p):
    hit = False
    for i in range(0, len(p), 2):
        x1, y1, x2, y2 = p[i - 2], p[i - 1], p[i], p[i + 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit
    

def make_sound(name, notes, length):
    path = os.path.join(App.get_running_app().user_data_dir, name + ".wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(22050)
        n = int(22050 * length)
        for freq in notes:
            f.writeframes(b"".join(
                struct.pack("<h", int(9000 * (1 - i / n) * math.sin(6.283 * freq * i / 22050)))
                for i in range(n)))
    return SoundLoader.load(path)
    
    
class Game(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.texts = {}
        self.sounds = {name: make_sound(name, notes, length) for name, notes, length in (
            ("drop", (880, 660), .07), ("deliver", (523, 659, 784, 1047), .12),
            ("splash", (220, 140), .18), ("lose", (392, 330, 262), .25))}
        self.snow = [[random.random(), random.random(), random.uniform(.03, .1)]
                     for _ in range(80)]
        self.reset("start")
        Clock.schedule_interval(self.update, 1 / 60)
        
    def reset(self, state="play"):
        self.state, self.t, self.left = state, 0, TIME_LIMIT
        self.pos_s, self.goal, self.dir = [50, 30], [50, 30], 1
        self.done, self.gift, self.sparks = {}, None, []
        self.msg, self.msg_t = "", 0
        self.clouds = [[random.uniform(0, 100), y, random.choice((-1, 1)) * random.uniform(5, 9)]
                       for y in (14, 33, 47)]
                       
    def P(self, x, y):
        return self.x + x * self.width / 100, self.y + y * self.height / 60
        
    def button(self):
        r = self.height * .11
        return self.right - r * 1.4, self.y + r * 1.4, r
        
    def say(self, msg):
        self.msg, self.msg_t = msg, 2
        
    def play(self, name):
        sound = self.sounds[name]
        if sound:
            sound.stop()
            sound.play()
            
    def on_touch_down(self, touch):
        if self.state != "play":
            if self.state == "start" or self.t > 1.5:
                self.reset()
            return True
        bx, by, r = self.button()
        if math.hypot(touch.x - bx, touch.y - by) < r:
            if not self.gift:
                self.gift = [self.pos_s[0], self.pos_s[1] - 6, 0]
                self.play("drop")
        else:
            touch.ud["steer"] = True
            self.on_touch_move(touch)
        return True
        
    def on_touch_move(self, touch):
        if touch.ud.get("steer"):
            gx = (touch.x - self.x) * 100 / self.width
            gy = (touch.y - self.y) * 60 / self.height + 12
            self.goal = [min(max(gx, 0), 100), min(gy, 56)]
                         
    def land(self):
        gx, gy, _ = self.gift
        self.gift = None
        for name, poly in LANDS.items():
            if inside(gx, gy, poly):
                if name in self.done:
                    self.play("splash")
                    return self.say(name + " already has its gifts!")
                self.done[name] = (gx, gy)
                self.play("deliver")
                self.say("Merry Christmas, " + name + "!")
                for _ in range(40):
                    a, v = random.uniform(0, 6.28), random.uniform(3, 14)
                    self.sparks.append([gx, gy, v * math.cos(a), v * math.sin(a), 1])
                if len(self.done) == len(LANDS):
                    self.state, self.t = "won", 0
                return 
        self.play("splash")
        self.say("Splash! That gift fell in the sea")
        
    def update(self, dt):
        dt = min(dt, .05)
        self.t += dt
        for f in self.snow:
            f[1] = (f[1] - f[2] * dt) % 1
        for s in self.sparks:
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[4] -= dt
        self.sparks = [s for s in self.sparks if s[4] > 0]
        if self.state == "play":
            self.left -= dt
            self.msg_t -= dt
            dx, dy = self.goal[0] - self.pos_s[0], self.goal[1] - self.pos_s[1]
            dist = math.hypot(dx, dy)
            if dist > .5:
                step = min(dist, 28 * dt)
                self.pos_s[0] += dx / dist * step
                self.pos_s[1] += dy / dist * step
                if abs(dx) > 1:
                    self.dir = 1 if dx > 0 else -1
            for c in self.clouds:
                c[0] = (c[0] + c[2] * dt + 10) % 120 - 10
                if math.hypot(c[0] - self.pos_s[0], c[1] - self.pos_s[1]) < 5:
                    self.left -= 4 * dt
                    self.say("Snow storm! You are losing time")
            if self.gift:
                self.gift[2] += dt
                if self.gift[2] >= .8:
                    self.land()
            if self.left <= 0 and self.state == "play":
                self.left, self.state, self.t = 0, "lost", 0
                self.play("lose")
        self.draw()
        
    def oval(self, x, y, w, h, color):
        Color(*color)
        Ellipse(pos=(x - w / 2, y - h / 2), size=(w, h))
        
    def text(self, s, x, y, size, color=(1, 1, 1, 1)):
        key = (s, int(size))
        if key not in self.texts:
            label = CoreLabel(text=s, font_size=int(size), bold=True)
            label.refresh()
            self.texts[key] = label.texture
        tex = self.texts[key]
        Color(*color)
        Rectangle(texture=tex, pos=(x - tex.width / 2, y - tex.height / 2), size=tex.size)
        
    def present(self, x, y, s):
        Color(.85, .1, .15)
        Rectangle(pos=(x - s / 2, y - s / 2), size=(s, s))
        Color(1, .85, .2)
        Line(points=[x, y - s / 2, x, y + s / 2], width=s * .08)
        Line(points=[x - s / 2, y, x + s / 2, y], width=s * .08)
        Line(circle=(x - s * .18, y + s * .65, s * .18), width=s * .06)
        Line(circle=(x + s * .18, y + s * .65, s * .18), width=s * .06)
        
    def santa(self):
        u = self.height / 60
        x, y = self.P(*self.pos_s)
        y += math.sin(self.t * 4) * .5 * u
        d = self.dir
        
        def X(v):
            return x + v * u * d
        brown = (.55, .33, .16)
        # reindeer
        for i in range(3):
            rx = 4.5 + i * 3.8
            ry = y + math.sin(self.t * 6 + i) * .4 * u
            Color(.9, .75, .2)
            Line(points=[X(1.5), y, X(rx), ry], width=1.2)
            Color(*brown)
            for k, off in enumerate((-.9, -.4, .4, .9)):
                swing = math.sin(self.t * 12 + i + k * 1.6) * .7
                Line(points=[X(rx + off), ry - .3 * u, X(rx + off + swing), ry - 2 * u], width=u * .18)
            self.oval(X(rx), ry, 2.7 * u, 1.5 * u, brown)
            self.oval(X(rx + 1.5), ry + u, 1.3 * u, u, brown)
            Line(points=[X(rx + 1.3), ry + 1.4 * u, X(rx + .9), ry + 2.5 * u, X(rx + .4), ry + 2.4 * u], width=u * .1)
            Line(points=[X(rx + 1.6), ry + 1.4 * u, X(rx + 2), ry + 2.5 * u, X(rx + 2.4), ry + 2.3 * u], width=u * .1)
            nose = (1, .1, .1) if i == 2 else (.15, .08, .05)
            self.oval(X(rx + 2.2), ry + .9 * u, .55 * u, .55 * u, nose)
        # gift sack, Santa, then sleigh
        self.oval(X(-2.4), y + 1.4 * u, 2.4 * u, 2.6 * u, (.2, .5, .25))
        self.oval(X(0), y + 1.2 * u, 2.2 * u, 2.4 * u, (.85, .08, .1))
        self.oval(X(.1), y + 2.8 * u, 1.3 * u, 1.3 * u, (1, .8, .65))
        self.oval(X(.4), y + 2.3 * u, 1.4 * u, u, (1, 1, 1))
        self.oval(X(-.1), y + 3.5 * u, 1.5 * u, .7 * u, (.85, .08, .1))
        self.oval(X(-.8), y + 3.7 * u, .6 * u, .6 * u, (1, 1, 1))
        Color(.7, .05, .08)
        Mesh(vertices=[c for px, py in ((-3.8, 1.4), (-3, -1), (1.6, -1), (2.4, .6), (-1, .2))
                       for c in (X(px), y + py * u, 0, 0)],
            indices=range(5), mode="triangle_fan")
        Color(1, .82, .2)
        Line(points=[X(-4), y - 1.9 * u, X(2), y - 1.9 * u, X(2.9), y - u], width=u * .2)
        
    def draw(self):
        u = self.height / 60
        self.canvas.clear()
        with self.canvas:
            Color(.04, .12, .28)
            Rectangle(pos=self.pos, size=self.size)
            for name, poly in LANDS.items():
                pts = [c for i in range(0, len(poly), 2) for c in self.P(poly[i], poly[i + 1])]
                Color(*((.35, .75, .4) if name in self.done else (.82, .88, .93)))
                tess = Tesselator()
                tess.add_contour(pts)
                if tess.tesselate():
                    for verts, idx in tess.meshes:
                        Mesh(vertices=verts, indices=idx, mode="triangle_fan")
                Color(.4, .55, .7)
                Line(points=pts, close=True, width=1.5)
                xs, ys = poly[0::2], poly[1::2]
                cx, cy = self.P(sum(xs) / len(xs), sum(ys) / len(ys))
                self.text(name, cx, cy, 2 * u, (.05, .1, .2, 1))
            for gx, gy in self.done.values():
                self.present(*self.P(gx, gy), 2.4 * u)
            for fx, fy, _ in self.snow:
                self.oval(self.x + fx * self.width, self.y + fy * self.height, .4 * u, .4 * u, (1, 1, 1, .7))
            for cx, cy, _ in self.clouds:
                x, y = self.P(cx, cy)
                for dx, dy, s in ((-3, 0, 4), (0, 1.2, 5.5), (3, 0, 4)):
                    self.oval(x + dx * u, y + dy * u, s * u * 1.2, s * u, (.45, .48, .6, .9))
            if self.state == "play":
                Color(1, .9, .3, .8)
                tx, ty = self.P(self.pos_s[0], self.pos_s[1] - 6)
                Line(circle=(tx, ty, u), width=1.3)
            if self.gift:
                gx, gy, age = self.gift
                k = min(age / .8, 1)
                x, y = self.P(gx, gy + 6 * (1 - k * k))
                self.present(x, y, (3.5 - 1.5 * k) * u)
            self.santa()
            for sx, sy, _, _, life in self.sparks:
                self.oval(*self.P(sx, sy), u * .8, u * .8, (1, .85, .3, life))
            top = self.top - 3 * u
            self.text(f"Gifts {len(self.done)}/5", self.x + 10 * u, top, 3 * u)
            self.text(f"Time {math.ceil(self.left)}", self.right - 10 * u, top, 3 * u)
            if self.msg_t > 0 and self.state == "play":
                self.text(self.msg, self.center_x, top, 3 * u, (1, .9, .4, 1))
            bx, by, r = self.button()
            self.oval(bx, by, 2 * r, 2 * r, (.85, .1, .15, .9))
            self.text("DROP", bx, by, r * .45)
            if self.state != "play":
                Color(0, 0, 0, .7)
                Rectangle(pos=self.pos, size=self.size)
                title = {"start": "Santa's World Delivery", "won": "All gifts delivered!",
                         "lost": "Christmas morning came too soon!"}[self.state]
                self.text(title, self.center_x, self.center_y + 8 * u, 5 * u, (1, .85, .3, 1))
                self.text("Drag to fly. Press DROP when the yellow ring is over land.",
                           self.center_x, self.center_y, 2.6 * u)
                self.text("Tap to play", self.center_x, self.center_y - 8 * u, 3.2 * u)
                
                
class SantaApp(App):
    def build(self):
        return Game()
        
        
if __name__ == "__main__":
    SantaApp().run()
    
            
            
