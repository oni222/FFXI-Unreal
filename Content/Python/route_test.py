"""Disposable-character travel smoke test, enabled by Server/check.py only."""
import unreal as u
import time

class RouteTest:
    def __init__(self,city):
        self.city=city
        self.plan=[(230,17719386),(230,231),(231,17723397),(231,230),(230,17719386),
                   (230,17719328),(230,100),(100,17187490),(100,230),(230,17719328),(230,0)]
        self.step=0
        self.start=time.monotonic()
        self.ready=self.start+1
        self.key=None

    def tick(self,dt):
        c=self.city
        now=time.monotonic()
        if not c.slots or now<self.ready: return
        if self.key:
            u.SystemLibrary.execute_console_command(c.world,'Input.-key '+self.key)
            self.key=None
        z,target=self.plan[0]
        if self.step==2 and target==c.travel.zone:
            self.plan.pop(0)
            self.step=0
            self.ready=now+1
            return
        if c.travel.zone!=z or c.travel.arrival or c.travel.wait or c.talk.wait: return
        pawn=u.GameplayStatics.get_player_pawn(c.world,0)
        if not pawn: return
        loc=pawn.get_actor_location()
        if not target:
            u.log('RouteTest complete')
            self.ready=float('inf')
            u.SystemLibrary.execute_console_command(c.world,'quit')
            return
        if self.step==0:
            if target<1000:
                x,y,h=c.travel.routes[z,target]
            else:
                pt=next((p for k,n,p in c.landmarks if k==target),None)
                if not pt: return
                x,y,h=pt
                x+=200
                y-=220
            u.GameplayStatics.get_player_controller(c.world,0).set_control_rotation(u.Rotator(yaw=100,pitch=-12))
            pawn.set_actor_location_and_rotation(u.Vector(x,y,h+120),u.Rotator(yaw=90),False,True)
            self.step=1
            self.ready=now+1.1
        elif self.step==1:
            u.log(f'RouteTest {z} -> {target} {loc} near={c.talk.near}')
            if target>1000:
                if target not in c.talk.near:
                    self.ready=float('inf')
                    u.SystemLibrary.execute_console_command(c.world,'quit')
                    return
                c.talk.close()
                c.talk.target=target
            self.key='F' if target<1000 else 'E'
            u.SystemLibrary.execute_console_command(c.world,'Shot')
            u.SystemLibrary.execute_console_command(c.world,'Input.+key '+self.key)
            self.step=2
            self.ready=now+1
        else:
            if target<1000 or not c.talk.lines: return
            if c.talk.quest:
                if c.talk.turn=='prince':
                    c.talk.index=int('Prince Trion' in ' '.join(c.talk.lines))
                c.talk.send(2)
                self.ready=now+.4
                return
            u.log(f'RouteTest response {c.talk.lines}')
            if not c.talk.lines[0].startswith(('Delivered.', 'Completed:', 'Quest accepted:')):
                self.ready=float('inf')
                u.SystemLibrary.execute_console_command(c.world,'quit')
                return
            self.plan.pop(0)
            self.step=0
            self.ready=now+.8
