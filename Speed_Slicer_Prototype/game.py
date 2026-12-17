"""Speed Slicer learning prototype. Review and adapt before assessed use."""
import tkinter as tk
from tkinter import simpledialog, messagebox
import sqlite3, hashlib, secrets, hmac, random, time, math
from pathlib import Path
from dataclasses import dataclass

W,H=900,540
TYPES={'Apple':'#ef4444','Mango':'#f59e0b','Kiwi':'#84cc16'}
CAPACITY=12

def intersects(a,b,x,y,r):
    dx,dy=b[0]-a[0],b[1]-a[1]
    length=dx*dx+dy*dy
    t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/length)) if length else 0
    return (a[0]+t*dx-x)**2+(a[1]+t*dy-y)**2<=r*r

def merge_items(items,kind):
    if items.get(kind,0)<3 or kind.startswith('Upgraded '): return False
    items[kind]-=3
    upgraded='Upgraded '+kind
    items[upgraded]=items.get(upgraded,0)+1
    return True

def digest(password,salt):
    return hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000)

class Store:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.executescript('CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt BLOB, hash BLOB); CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, name TEXT REFERENCES users(name), mode TEXT, score INTEGER, combo INTEGER, duration REAL);')
    def register(self,name,password):
        if not (3<=len(name)<=20 and all(c.isalnum() or c=='_' for c in name)): return False
        if not (len(password)>=8 and any(c.isupper() for c in password) and any(c.islower() for c in password) and any(c.isdigit() for c in password)): return False
        salt=secrets.token_bytes(16)
        try:
            with self.db: self.db.execute('INSERT INTO users VALUES (?,?,?)',(name,salt,digest(password,salt)))
        except sqlite3.IntegrityError: return False
        return True
    def login(self,name,password):
        row=self.db.execute('SELECT salt,hash FROM users WHERE name=?',(name,)).fetchone()
        return bool(row and hmac.compare_digest(row[1],digest(password,row[0])))
    def save(self,name,mode,score,combo,duration):
        with self.db: self.db.execute('INSERT INTO runs(name,mode,score,combo,duration) VALUES (?,?,?,?,?)',(name,mode,score,combo,duration))
    def best(self,name,mode):
        return self.db.execute('SELECT COALESCE(MAX(score),0) FROM runs WHERE name=? AND mode=?',(name,mode)).fetchone()[0]

@dataclass
class Fruit:
    kind:str; x:float; y:float; vx:float; vy:float; r:int=25

class Game:
    def __init__(self,root):
        self.root=root; self.store=Store(Path(__file__).with_name('scores.db')); self.user=None; self.running=False
        root.title('Speed Slicer'); root.geometry('900x620'); root.resizable(False,False)
        self.bar=tk.Frame(root); self.bar.pack(fill='x')
        self.canvas=tk.Canvas(root,width=W,height=H,bg='#17243a',highlightthickness=0); self.canvas.pack()
        self.canvas.bind('<ButtonPress-1>',self.press); self.canvas.bind('<B1-Motion>',self.drag); self.canvas.bind('<ButtonRelease-1>',lambda e:setattr(self,'previous',None))
        root.bind('<Escape>',lambda e:self.menu()); self.menu()
    def buttons(self,options):
        for w in self.bar.winfo_children(): w.destroy()
        for label,fn in options: tk.Button(self.bar,text=label,command=fn).pack(side='left',padx=4,pady=8)
    def text(self,x,y,s,size=20): self.canvas.create_text(x,y,text=s,fill='white',font=('Arial',size,'bold'))
    def auth(self,register=False):
        name=simpledialog.askstring('Account','Username:',parent=self.root)
        if name is None:return
        pw=simpledialog.askstring('Account','Password:',show='*',parent=self.root)
        if pw is None:return
        ok=self.store.register(name,pw) if register else self.store.login(name,pw)
        if ok:self.user=name;self.menu()
        else:messagebox.showerror('Account','Invalid details or username already used.' if register else 'Incorrect credentials.')
    def menu(self):
        self.running=False; self.canvas.delete('all')
        self.text(W/2,100,'SPEED SLICER',40)
        if not self.user:
            self.buttons([('Log in',lambda:self.auth()),('Register',lambda:self.auth(True))]); self.text(W/2,210,'Create an account or log in');return
        self.buttons([(m,lambda m=m:self.start(m)) for m in ['Main','Time Trial','Practice','Tutorial']]+[('Log out',self.logout)])
        self.text(W/2,200,'Welcome, '+self.user); self.text(W/2,260,'Drag across fruit to slice. Avoid obstacles.',18)
        self.text(W/2,310,'Merge 3 matching fruits using the buttons above.',18)
    def logout(self): self.user=None; self.menu()
    def start(self,mode):
        self.mode=mode; self.running=True; self.fruits=[]; self.items={}; self.score=self.misses=self.combo=self.maxcombo=0; self.lastslice=None; self.previous=None
        self.started=self.last=time.monotonic(); self.nextspawn=self.started; self.token=object()
        self.buttons([('Menu',self.menu)]+[(f'Merge {k}',lambda k=k:self.merge(k)) for k in TYPES]); self.tick(self.token)
    def merge(self,k):
        if self.running: merge_items(self.items,k)
    def press(self,e): self.previous=(e.x,e.y); self.drag(e)
    def drag(self,e):
        if not self.running:return
        point=(e.x,e.y); a=self.previous or point; self.previous=point
        now=time.monotonic()
        for f in self.fruits[:]:
            if not intersects(a,point,f.x,f.y,f.r):continue
            self.fruits.remove(f)
            if f.kind=='Obstacle':self.finish('Obstacle sliced');return
            self.combo=self.combo+1 if self.lastslice is not None and now-self.lastslice<=.1 else 1
            self.lastslice=now; self.maxcombo=max(self.maxcombo,self.combo); self.score+=self.combo
            self.items[f.kind]=self.items.get(f.kind,0)+1
            if self.mode=='Main' and sum(self.items.values())>=CAPACITY:self.finish('Storage full');return
    def tick(self,token):
        if not self.running or token is not self.token:return
        now=time.monotonic(); dt=min(now-self.last,.05); self.last=now; elapsed=now-self.started
        if self.mode=='Time Trial' and elapsed>=60:self.finish('Time up');return
        if now>=self.nextspawn:
            kind='Obstacle' if self.mode=='Main' and random.random()<.12 else random.choice(list(TYPES))
            self.fruits.append(Fruit(kind,random.randint(65,W-65),H+25,random.uniform(-55,55),random.uniform(-720,-640)))
            self.nextspawn=now+max(.35,1.1-elapsed*.008)
        for f in self.fruits[:]:
            f.vy+=650*dt; f.x+=f.vx*dt; f.y+=f.vy*dt
            if f.y>H+f.r and f.vy>0:
                self.fruits.remove(f)
                if f.kind!='Obstacle':self.misses+=1
        if self.mode=='Main' and self.misses>=5:self.finish('Five misses');return
        self.canvas.delete('all')
        for f in self.fruits:
            self.canvas.create_oval(f.x-f.r,f.y-f.r,f.x+f.r,f.y+f.r,fill=TYPES.get(f.kind,'#334155'),outline='white',width=2)
            self.text(f.x,f.y,'!' if f.kind=='Obstacle' else f.kind[0],15)
        self.text(W/2,25,f'Score {self.score}     Misses {self.misses}     Combo {self.combo if self.lastslice and now-self.lastslice<=.1 else 0}',18)
        self.text(W/2,55,'  |  '.join(f'{k}: {v}' for k,v in self.items.items() if v) or 'Storage empty',13)
        if self.mode=='Time Trial':self.text(75,85,f'{max(0,math.ceil(60-elapsed))}s',18)
        if self.mode=='Tutorial':self.text(W/2,95,'Hold and drag. Slice 3 matching fruits, then merge.',15)
        self.root.after(16,lambda:self.tick(token))
    def finish(self,reason):
        self.running=False
        self.store.save(self.user,self.mode,self.score,self.maxcombo,time.monotonic()-self.started)
        self.canvas.delete('all'); self.text(W/2,160,reason,32); self.text(W/2,240,f'Score: {self.score}   Best: {self.store.best(self.user,self.mode)}')
        self.buttons([('Restart',lambda:self.start(self.mode)),('Menu',self.menu)])

if __name__=='__main__': Game(tk.Tk()).root.mainloop()
