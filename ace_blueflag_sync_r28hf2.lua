-- ACE Blueflag Patrol | R28-HF26 1026 | CSP online script. Test sessions only.
-- One client per player. Each copy changes only its own car. No commands from chat or driver names.
local me=ac.getCar(0)
local reset=me.resetCounter
local saved,entries,seen,spent={},{},{},{}
local clock,check,active=0,nil,false
local function log(s) ac.log('[ACE-TRAP HF26] '..s) end
local function available(f) return type(f)=='function' or type(f)=='cdata' end
local function read(k)
  local ok,v=pcall(function() return me[k] end)
  if ok and type(v)=='number' and v==v then return v end
end
local setters={ballast=physics.setCarBallast,restrictor=physics.setCarRestrictor}
local function write(k,v)
  if not available(setters[k]) then log('unavailable '..k);return false end
  local ok,r=pcall(setters[k],0,v)
  if not ok or r==false then log('failed '..k..' '..tostring(r));return false end
  return true
end
local tries=0
local function verify()
  if not check or clock<check.at then return end
  for k,v in pairs(check.values) do
    local actual=read(k)
    local ok=actual and math.abs(actual-v)<.5
    log(check.label..' '..k..' requested='..v..' read='..tostring(actual)..(ok and ' OK' or ' UNCONFIRMED'))
    if check.label=='restore' and ok then saved[k]=nil end
  end
  if check.label=='restore' and next(saved) and tries>=3 then
    log('restore UNCONFIRMED after 3 attempts, no further writes')
    saved={}
  end
  check=nil
end
local function setPenalty(on,force)
  if on==active and not force then
    if not on and next(saved) and not check then
      tries=tries+1
      for k,v in pairs(saved) do write(k,v) end
      check={label='restore',values=saved,at=clock+1}
    end
    return
  end
  active=on
  if on then
    tries=0
    local desired={}
    for _,k in ipairs({'ballast','restrictor'}) do
      local v=saved[k] or read(k)
      if v then
        local n=k=='ballast' and (v+100) or 300
        if write(k,n) then saved[k]=v;desired[k]=n end
      else log('missing baseline '..k) end
    end
    check={label='apply',values=desired,at=clock+.25}
  else
    tries=1
    for k,v in pairs(saved) do write(k,v) end
    check=next(saved) and {label='restore',values=saved,at=clock+.25} or nil
    if check then log('restore requested') end
  end
end
-- Only the simulation that owns the target reads its gas input.
-- Releasing the pedal resets the entire streak, including while the reel is slack.
local tyreSeconds=3
local function tyreTick(e,target,dt,confirmed)
  local w=target.wheels[e.wheel]
  if not w then e.gasTime=0;return end
  if e.checkTyre then
    e.checkTyre=e.checkTyre-dt
    if e.checkTyre<=0 then
      log('target='..e.target..' wheel='..e.wheel..' isBlown='..tostring(w.isBlown)..(w.isBlown and ' OK' or ' UNCONFIRMED'))
      e.checkTyre=nil
    end
  end
  if spent[e.id]==e.key then return end
  if w.isBlown then spent[e.id]=e.key;return end
  if not ((target.gas or 0)>0) then
    if (e.gasTime or 0)>=1 then log(string.format('wheel=%d gas reset after %.3fs',e.wheel,e.gasTime)) end
    e.gasTime=0
    return
  end
  local prev=e.gasTime or 0
  e.gasTime=math.min(tyreSeconds,prev+dt)
  if prev<1.5 and e.gasTime>=1.5 then log('wheel='..e.wheel..' gas 1.5/3s') end
  if e.gasTime+2e-7<tyreSeconds or not confirmed then return end
  spent[e.id]=e.key
  local ok,res=pcall(physics.blowTyres,e.target,e.wheel)
  local done=ok and res~=false
  log('target='..e.target..' wheel='..e.wheel..' gas=3000ms '..(done and 'blowTyres requested' or 'blowTyres failed '..tostring(res)))
  if done then e.checkTyre=.25 end
end
-- Per-frame fallback on CSP builds that do not expose the setter in a worker.
-- No persistent control override: stop sending zero angular speed on release.
local function lockFrame(e)
  local ok,res=pcall(physics.setWheelAngularVelocity,e.target,e.wheel,0)
  local outcome=ok and res~=false and 'requested' or 'unavailable'
  if outcome~=e.lockStatus then
    log('target='..e.target..' wheel='..e.wheel..' lock frame '..outcome)
    e.lockStatus=outcome
  end
end
local function wireLayout()
  local s=ac.StructItem
  return {s.key('ACE.Blueflag.R28.HF26'), seq=s.uint16(),flags=s.uint8(),voice=s.uint8(),cue=s.uint16(),
    mode=s.uint8(),age=s.uint8(),target=s.uint16(),wheel=s.uint8(),capture=s.uint16(),ms=s.uint16(),mm=s.uint16(),
      board=s.uint8(),travel=s.uint8(),displayMS=s.uint32()}
end
local function newer(seq,old)
  if not old then return true end
  local d=(seq-old)%65536
  return d>0 and d<32768
end
-- TRAP V2. Fishing reel. Paid length and actual eye-to-wheel distance are independent.
local travelLimit,initialMin,normalLoad=6,.83,14101.315671407301
-- HF26: the reel has a travel limit, the strap fails only under load.
local breakLoad=normalLoad*12*1.50*1.20
local function kg(car)
  if not car then return 1355 end
  -- Some CSP contexts lack a public mass or access to the other car data.
  -- Estimate only the compliance. AC still integrates both actual masses and inertias.
  local ok,m=pcall(function() return car.mass end)
  if not ok or type(m)~='number' or not (m>=150 and m<=6000) then
    ok,m=pcall(function() return ac.INIConfig.carData(car.index,'car.ini'):get('BASIC','TOTALMASS',1355) end)
  end
  return ok and type(m)=='number' and m>=150 and m<=6000 and m or 1355
end
local function effectiveMass(track,a,b)
  if not track.webMu or not track.prevLen or track.webA~=a or track.webB~=b then
    local x,y=kg(a),kg(b)
    track.webMu=x*y/(x+y)
    track.webA,track.webB=a,b
  end
  return track.webMu
end
local maxWind,windWait,slipLoad=.90,.18,8200
local function axial(rest,length,rate)
  local gain=travelLimit/rest
  local e=math.max(0,length-rest)*gain
  local s=math.min(1,e/.038)
  local engaged=s*s*(3-2*s)
  local damping=6300*math.sqrt(gain)*engaged
  return math.max(0,46000*e*(1+1.8*e)+damping*rate),damping,engaged
end
local function lineLoad(rest,length,rate,dt,shock,wind,mu)
  if not (length>=0 and length<math.huge and math.abs(rate)<math.huge and math.abs(rest)<math.huge
        and dt>=0 and dt<math.huge and (shock or 0)>=0 and (shock or 0)<math.huge
        and (mu or 677.5)>0 and (mu or 677.5)<math.huge) then
    return 0,initialMin,true,'invalid'
  end
  rest=math.min(travelLimit,math.max(initialMin,rest))
  local demand,damping,engaged=axial(rest,length,rate)
  local reel=0
  if rest<travelLimit and rate>0 and dt>0 and demand>slipLoad then
    -- The clutch pays out under load. A sharp pull can use the available line before
    -- testing the residual tension. No further line can leave the reel at the stop.
    -- Solve the slipping clutch against the final extension. Paying out a
    -- full frame of speed first could remove the entire load at low FPS.
    local lo,hi=0,math.min(6,(travelLimit-rest)/dt,rate)
    if axial(rest+hi*dt,length,rate-hi)>slipLoad+5700*hi then
      reel=hi
    else
      for _=1,14 do
        local mid=.5*(lo+hi)
        if axial(rest+mid*dt,length,rate-mid)>slipLoad+5700*mid then lo=mid else hi=mid end
      end
      reel=lo
    end
  elseif wind and rest>initialMin and dt>0 and demand<slipLoad then
    -- Recover slack and reduce motor speed as the tension rises.
    reel=-math.min(maxWind,(rest-initialMin)/dt,(slipLoad-demand)/(2300+damping))
  end
  local paid=math.min(travelLimit,math.max(initialMin,rest+reel*dt))
  if reel~=0 then
    -- Winding changes the extension rate of the spring. There is no vehicle teleport
    -- and no second force added by the motor. Take-up cannot push a slack tether.
    demand,damping,engaged=axial(paid,length,rate-reel)
  end
  if demand<1e-6 then demand=0 end
  local side=(shock or 0)*math.min(1,demand/slipLoad)*engaged*(normalLoad*10/breakLoad)
  if demand>breakLoad then return 0,paid,true,'load',demand,side,reel end
  if demand+side*breakLoad>breakLoad then return 0,paid,true,'swerve',demand,side,reel end
  -- The spring sets the raw web load. The compliant coupling transmits
  -- that load progressively, bounding relative acceleration on violent tugs.
  -- One force in N, never an impulse or a fraction of a per-frame update.
  local yieldN=(mu or 677.5)*52
  local pull=demand/(1+demand/yieldN)
  return pull,paid,false,nil,demand,side,reel
end
-- Only the driver's car can release a capture. The peer estimates the same load for prediction.
-- Compare chassis directions in the patrol's frame. Taking their difference cancels
-- a shared bend. The side speed is relative, so high road speed alone does nothing.
local function sideStress(t,a,b,dt)
  if not a or not b then return 0 end
  local sine,cosine=a.side:dot(b.look),a.look:dot(b.look)
  local angle=math.atan2(sine,cosine)
  local old=t.webAngle
  t.webAngle=angle
  if not t.prevLen or not old or dt<=0 or dt>.125 then
    t.webSide,t.webTurn,t.webShock,t.webNext,t.webLastShock=0,0,0,0,0
    return 0
  end
  local delta=angle-old
  if delta>math.pi then delta=delta-2*math.pi elseif delta< -math.pi then delta=delta+2*math.pi end
  -- Signed smoothing rejects alternating network jitter. Limit the effect of a single bad pose.
  local f=1-math.exp(-dt/.075)
  local drift=math.max(-8,math.min(8,(b.velocity-a.velocity):dot(a.side)))
  local omega=math.max(-3.2,math.min(3.2,delta/dt))
  t.webSide=t.webSide+(drift-t.webSide)*f
  t.webTurn=t.webTurn+(omega-t.webTurn)*f
  -- Calibrated dimensionless shock load. A steady heading offset is harmless.
  -- Heading changes below 7 degrees and ordinary steering corrections have a dead band.
  local yawWeight=math.min(1,math.max(0,(math.abs(angle)-.122173)/.174533))
  local slide=math.max(0,math.abs(t.webSide)-1)/3.3
  local swing=math.max(0,math.abs(t.webTurn)-.3)/.8
  local target=math.min(2.2,slide*slide+yawWeight*swing*swing)
  -- An isolated bad transform cannot qualify as a sustained impact.
  local sustained=math.min(target,t.webLastShock or 0)
  t.webLastShock=target
  t.webShock=t.webShock+(sustained-t.webShock)*(1-math.exp(-dt/.105))
  return t.webShock
end
local staticRange=(math.sqrt(1+7.2*normalLoad/46000)-1)/3.6
local function sampleLine(track,rest,length,rate,dt,a,b)
  local mu=effectiveMass(track,a,b)
  local shock=sideStress(track,a,b,dt)
  if not track.prevLen then track.webQuiet=0 end
  if rest<travelLimit and track.prevLen and length-track.prevLen>
      math.max(0,rate,track.prevRate)*dt+staticRange then
    rest=math.min(travelLimit,math.max(rest,length))
  end
  -- Outward relative speed also catches a downhill pull with no throttle.
  -- Hysteresis is on resumption only. The brake or opposed load stops winding immediately.
  local braking=a and (a.brake or 0)>.02
  local driving=b and (b.gas or 0)>.04 and rate>-.20
  local separating=track.prevLen and length-track.prevLen>.003+.10*dt
  local resisting=separating or rate>.08 or shock>.03 or axial(rest,length,rate)>=slipLoad
  if braking or driving or resisting or dt<=0 or dt>.125 then
    track.webQuiet=0
  else
    track.webQuiet=math.min(windWait,(track.webQuiet or 0)+dt)
  end
  track.prevLen,track.prevRate=length,rate
  local f,paid,snap,why,demand,side,reel=lineLoad(rest,length,rate,dt,shock,track.webQuiet>=windWait-1e-8,mu)
  -- Dissipate stored energy on the return stroke. A passive damper can
  -- unload the web but cannot generate thrust or oppose free reel take-up.
  local closing=math.min(0,rate-(reel or 0))
  if f>0 and closing<0 then f=math.max(0,f+mu*10*closing) end
  track.webReel=reel or 0
  track.webMode=snap and 'release' or track.webReel>0 and 'out' or track.webReel<0 and 'in'
    or braking and 'brake' or driving and 'gas' or resisting and 'load'
    or paid<=initialMin and 'minimum' or 'wait'
  return f*.5*.70,paid,snap,why,demand,side
end
local function connectPull()
  local s=ac.StructItem
  return ac.connect({s.key('ACE.TRAP.HF8.local'),
    seq=s.uint32(),target=s.uint16(),wheel=s.uint8(),capture=s.uint16(),sr=s.uint32(),tr=s.uint32(),
    a=s.vec3(),b=s.vec3(),force=s.vec3()},false,ac.SharedNamespace.CarScript)
end
local sourceLink,sourceSeq,sourceAge=nil,nil,0
local function readPull(dt,sim)
  if ac.getCarID(0)~='lmgt3_bmw_m4_gt3' then return end
  if not sourceLink then sourceLink=connectPull() end
  local r=sourceLink
  local seq=r.seq
  if seq==sourceSeq then sourceAge=sourceAge+dt else sourceAge=0;sourceSeq=seq end
  local i=r.target
  if seq%2~=0 or sourceAge>.10 or i<=0 or i>=sim.carsCount or (r.wheel~=2 and r.wheel~=3) then return end
  local me,t=ac.getCar(0),ac.getCar(i)
  if not me or not t or r.sr~=me.resetCounter or r.tr~=t.resetCounter then return end
  if sim.isOnlineRace and (not me.isConnected or not t.isConnected) then return end
  local a,b,f=r.a:clone(),r.b:clone(),r.force:clone()
  local n=f:length()
  if i~=r.target or seq~=r.seq or not (n>0 and n<=156001) then return end
  return i,a,b,f
end
-- A per-tick worker keeps continuous loads independent of the client's render rate.
-- Publish the sum and torque-equivalent lever for each of the three possible attachment sites.
local busCode=[[
local bus=ac.connect({ac.StructItem.key('ACE.TRAP.HF8.pull'),
  seq=ac.StructItem.uint32(),alive=ac.StructItem.uint32(),running=ac.StructItem.uint8(),
  left=ac.StructItem.uint8(),right=ac.StructItem.uint8(),lockOK=ac.StructItem.uint8(),
  front=ac.StructItem.vec3(),rearL=ac.StructItem.vec3(),rearR=ac.StructItem.vec3(),
  a=ac.StructItem.vec3(),b=ac.StructItem.vec3(),c=ac.StructItem.vec3()
},false,ac.SharedNamespace.ServerScript)
]]
local bus=ac.connect({ac.StructItem.key('ACE.TRAP.HF8.pull'),
  seq=ac.StructItem.uint32(),alive=ac.StructItem.uint32(),running=ac.StructItem.uint8(),
  left=ac.StructItem.uint8(),right=ac.StructItem.uint8(),lockOK=ac.StructItem.uint8(),
  front=ac.StructItem.vec3(),rearL=ac.StructItem.vec3(),rearR=ac.StructItem.vec3(),
  a=ac.StructItem.vec3(),b=ac.StructItem.vec3(),c=ac.StructItem.vec3()
},false,ac.SharedNamespace.ServerScript)
bus.running=0;bus.seq=0;bus.alive=0;bus.lockOK=0;bus.left=0;bus.right=0
local workerCode=busCode..[[
local last,age=0,0
local function lock(wheel)
  if bus.lockOK==2 then return end
  local ok,res=pcall(physics.setWheelAngularVelocity,0,wheel,0)
  bus.lockOK=ok and res~=false and 1 or 2
end
local function apply(point,f)
  if f:dot(f)>.000001 then physics.addForce(0,point,true,f,false) end
end
function script.update(dt)
  bus.alive=(bus.alive+1)%2147483646
  if bus.running==0 then return end
  local seq=bus.seq
  if seq%2~=0 then return end
  if last~=seq then last=seq;age=0 else age=age+dt end
  if age>.1 then return end
  local a,b,c=bus.a:clone(),bus.b:clone(),bus.c:clone()
  local f,l,r=bus.front:clone(),bus.rearL:clone(),bus.rearR:clone()
  local left,right=bus.left,bus.right
  if seq~=bus.seq or bus.running==0 then return end
  if left==1 then lock(2) end
  if right==1 then lock(3) end
  apply(a,f);apply(b,l);apply(c,r)
end
]]
local worker,attempted,alive,quiet=nil,false,0,0
local function stop()
  bus.running=0
end
local function start()
  if attempted then return end
  attempted=true
  if not available(physics.startPhysicsWorker) then return end
  local ok,res=pcall(physics.startPhysicsWorker,workerCode,{},function(err)
    if err then stop();ac.log('TRAP worker '..tostring(err)) end
  end)
  if ok then worker=res else ac.log('TRAP worker '..tostring(res)) end
end
local lastPath
local function dispatch(points,forces,dt,locks)
  if not next(forces) and not next(locks) then stop();return end
  start()
  if alive~=bus.alive then alive=bus.alive;quiet=0 else quiet=quiet+dt end
  local path=alive>0 and quiet<.08 and 'worker' or 'frame'
  if path~=lastPath then lastPath=path;log('force path='..path) end
  for wheel,e in pairs(locks) do
    if path~='worker' or bus.lockOK~=1 then lockFrame(e)
    elseif e.lockStatus~='worker' then
      e.lockStatus='worker';log('wheel='..wheel..' lock worker requested')
    end
  end
  if path=='worker' then
    local n=(bus.seq+2)%2147483646
    bus.seq=n-1
    bus.left=locks[2] and 1 or 0;bus.right=locks[3] and 1 or 0
    bus.a=points[1] or vec3();bus.b=points[2] or vec3();bus.c=points[3] or vec3()
    bus.front=forces[1] or vec3();bus.rearL=forces[2] or vec3();bus.rearR=forces[3] or vec3()
    bus.seq=n;bus.running=1
  else
    stop()
    for i,f in pairs(forces) do
      local ok,err=pcall(physics.addForce,0,points[i],true,f,false)
      if not ok and lastPath~='error' then log('force failed '..tostring(err));lastPath='error' end
    end
  end
end
local function syncSlot(index)
  local s=ac.StructItem
  return ac.connect({s.key('ACE.Blueflag.HF26.state.'..index),valid=s.uint8(),sid=s.uint16(),
      seq=s.uint16(),ageMs=s.uint16(),flags=s.uint8(),mode=s.uint8(),age=s.uint8(),target=s.uint16(),
      wheel=s.uint8(),capture=s.uint16(),ms=s.uint16(),mm=s.uint16(),
      board=s.uint8(),travel=s.uint8(),displayMS=s.uint32()},false,ac.SharedNamespace.CarScript)
end
-- Session-local, one-way copy of the last live packet. No new network traffic.
-- Never use this copy for physics, PA cues, or for accepting commands.
local slots={}
local settings
local function readInputs()
  local option=1
  if ac.configValues then
    local v=ac.configValues({pitFlashInput=option})
    if v and (v.pitFlashInput==1 or v.pitFlashInput==2 or v.pitFlashInput==3) then option=v.pitFlashInput end
  end
  settings=ac.connect({ac.StructItem.key('ACE.Blueflag.HF2.inputs'),input=ac.StructItem.uint8()},false,ac.SharedNamespace.CarScript)
  settings.input=option
  log('pitFlashInput='..option)
end
local function retire(i)
  local q=slots[i]
  if q and q.data then q.data.valid=0 end
  slots[i]=nil
end
local function remember(sender,m)
  local i=sender.index
  local q=slots[i]
  if not q or q.sid~=sender.sessionID then
    retire(i)
    local ok,data=pcall(syncSlot,i)
    q={sid=sender.sessionID,data=ok and data or nil}
    slots[i]=q
    log('stream sid='..sender.sessionID..' car='..i..' cache='..tostring(q.data~=nil))
  end
  if q.flags~=m.flags or q.mode~=m.mode or q.capture~=m.capture or q.target~=m.target then
    log('state sid='..q.sid..' seq='..m.seq..' flags='..m.flags..' mode='..m.mode..' target='..m.target)
  end
  q.flags,q.mode,q.capture,q.target=m.flags,m.mode,m.capture,m.target
  local d=q.data
  if not d or i==0 then return end
  d.valid=0
  if m.mode>5 or (m.mode==3 and (m.target==0 or (m.wheel~=2 and m.wheel~=3))) then return end
  d.sid=sender.sessionID;d.seq=m.seq;d.ageMs=0
  d.flags=m.flags;d.mode=m.mode;d.age=m.age;d.target=m.target
  d.wheel=m.wheel;d.capture=m.capture;d.ms=m.ms;d.mm=m.mm
  d.board=m.board;d.travel=m.travel;d.displayMS=m.displayMS
  q.at=clock
  d.valid=1
end
local function tickSlots()
  for i,q in pairs(slots) do
    local c=ac.getCar(i)
    if not c or c.isConnected==false or c.sessionID~=q.sid then retire(i)
    elseif q.at and q.data then
      local age=clock-q.at
      if age>(q.mode==3 and .60 or 1.50) then
        q.data.valid=0;q.at=nil
      else q.data.ageMs=math.floor(1000*age+.5) end
    end
  end
end
local function clearSlots()
  for i in pairs(slots) do retire(i) end
end
local cacheError
local function optional(fn,...)
  local ok,err=pcall(fn,...)
  if not ok and err~=cacheError then cacheError=err;log('cache unavailable '..tostring(err)) end
end

local function clear(reason)
  optional(clearSlots)
  stop()
  if next(entries) then log('clear '..reason) end
  entries={};seen={};spent={}
  setPenalty(false,true)
end
local function drop(id,why)
  local e=entries[id]
  if not e then return end
  entries[id]=nil
  stop()
  log('release src='..id..' target='..e.sid..' reason='..why)
  for _,x in pairs(entries) do if x.target==0 then return end end
  setPenalty(false)
end
local function pointsOf(e)
  local a,b=ac.getCar(e.src),ac.getCar(e.target)
  if not a or not b or a.isConnected==false or b.isConnected==false
      or a.sessionID~=e.id or b.sessionID~=e.sid or a.resetCounter~=e.sr or b.resetCounter~=e.tr
      or ac.getCarID(a.index)~='lmgt3_bmw_m4_gt3' then return end
  local w=b.wheels[e.wheel]
  if not w then return end
  local start=(a.bodyTransform or a.transform):transformPoint(vec3(0,.137,2.514))
  local r=math.max(.18,math.min(.55,w.tyreRadius or .33))+.008
  local finish=w.position-b.look*(.86*r)-b.up*(.39*r)
  return a,b,start,finish,w
end
local function receive(sender,m)
  local sim=ac.getSim()
  if not sender or sim.isReplayActive or sim.isInMainMenu or sim.isPaused
      or me.isConnected==false or ac.getCarID(sender.index)~='lmgt3_bmw_m4_gt3' then return end
  local id=sender.sessionID
  if sender.isConnected==false then drop(id,'disconnect');seen[id]=nil;return end
  local r=seen[id]
  if r and r.index==sender.index and clock-r.t<4 and not newer(m.seq,r.seq) then return end
  seen[id]={seq=m.seq,index=sender.index,t=clock}
  optional(remember,sender,m)
  -- Our own front load comes directly from the driver's local attachment.
  -- Never count an optional network echo as a second force.
  if sender.index==0 then return end
  if m.mode~=3 or m.target==0 or m.capture==0 or m.ms>10000 or m.mm<830 or m.mm>6000
     or math.floor(m.flags/8)%2~=1 or (m.wheel~=2 and m.wheel~=3)
     or m.target~=me.sessionID+1 then drop(id,'state');return end
  local e=entries[id]
  if e and (e.capture~=m.capture or e.src~=sender.index or e.wheel~=m.wheel or e.sid~=m.target-1) then
    drop(id,'changed');e=nil
  end
  if e and m.ms<e.ms then return end
  if not e then
    local t=me
    if not t or t.index==sender.index or not t.wheels[m.wheel] or t.isConnected==false then return end
    if t.look:dot(sender.look)<.55 then return end
    local wheel=t.wheels[m.wheel]
    local offset=wheel.position-sender.position
    -- Sanity check when accepting a new peer only, never on a live line.
    if offset:dot(sender.look)<0 or offset:length()>12 then return end
    local key=table.concat({m.capture,t.sessionID,m.wheel},'/')
    e={src=sender.index,id=id,target=t.index,sid=t.sessionID,wheel=m.wheel,key=key,capture=m.capture,
      elapsed=0,sr=sender.resetCounter,tr=t.resetCounter}
    local a,b,p,q=pointsOf(e)
    if not a or (q-p):length()<.0001 then return end
    entries[id]=e
    log('catch src='..id..' target='..e.sid..' wheel='..e.wheel..' capture='..e.capture..' local='..me.sessionID)
  end
  e.last=clock;e.paid=m.mm/1000;e.ms=m.ms
end
local function frame(dt)
  local points,forces,locks={},{},{}
  local own,i,p,_,f=pcall(readPull,dt,ac.getSim())
  if own and i then points[1]=p;forces[1]=f end
  local loaded=false
  for id,e in pairs(entries) do
    local a,b,p,q,w=pointsOf(e)
    if not a then drop(id,'car/reset')
    elseif clock-e.last>1.10 then drop(id,'timeout')
    else
      local d=q-p
      local length=d:length()
      local dir=d/math.max(.0001,length)
      local f,paid,snap,why=sampleLine(e,e.paid,length,(b.velocity-a.velocity):dot(dir),dt,a,b)
      if why=='invalid' then drop(id,'invalid')
      else
        -- The capturing client owns the release. A prediction from a delayed
        -- remote transform must not cancel or re-catch the same capture.
        e.elapsed=e.elapsed+dt
        e.paid=paid
        loaded=true
        -- Only this client's own rear wheel can be controlled. Never infer
        -- accelerator use from wheel speed or from the patrol's timer.
        if e.target==0 then
          locks[e.wheel]=e
          tyreTick(e,b,dt,e.ms>=tyreSeconds*1000 and clock-e.last<=.60)
        end
        if not snap and f>0 then
          local t,site=me.transform,e.wheel
          local rel=q-t.position
          points[site]=vec3(rel:dot(t.side),rel:dot(t.up),rel:dot(t.look))
          forces[site]=(forces[site] or vec3())-dir*f
          if not e.pullLogged and f>50 then
            e.pullLogged=true
            log(string.format('pull requested N=%.0f length=%.3f role=target',f,length))
          end
        end
      end
    end
  end
  setPenalty(loaded)
  verify()
  dispatch(points,forces,dt,locks)
end
-- HF26.ONLINE.BEGIN
local checkHF26
do
  -- HF26 local installation check. This structure carries no gameplay data.
  local function connectCheck()
    local s=ac.StructItem
    return ac.connect({s.key('ACE.BP28.HF26.check.1026'),
      driverTick=s.uint32(),viewerTick=s.uint32(),onlineTick=s.uint32(),
      cfgCar=s.uint8(),cfgSkin=s.uint8(),equipment=s.uint8()},false,ac.SharedNamespace.CarScript)
  end
  local link
  checkHF26=function()
    if not link then
      link=connectCheck()
      ac.onRelease(function() link.onlineTick=0 end)
    end
    link.onlineTick=(link.onlineTick%1000000000)+1
  end
end
-- HF26.ONLINE.END
local lastError
function script.frameBegin(dt,gameDT)
  local sim=ac.getSim()
  if me.resetCounter~=reset or sim.isInMainMenu or sim.isReplayActive or me.isConnected==false then
    reset=me.resetCounter
    stop()
    if active or next(entries) or next(slots) then clear('reset/menu') end
    return
  end
  dt=gameDT or dt
  if dt<=0 or sim.isPaused then stop();return end
  if checkHF26 then
    local activeCheck,failed=pcall(checkHF26)
    if not activeCheck then checkHF26=nil;log('online version check unavailable '..tostring(failed)) end
  end
  clock=clock+dt
  optional(tickSlots)
  for id,r in pairs(seen) do
    local c=ac.getCar(r.index)
    if not c or not c.isConnected or c.sessionID~=id then seen[id]=nil;spent[id]=nil;drop(id,'disconnect') end
  end
  local ok,err=pcall(frame,dt)
  if not ok then
    clear('error')
    if err~=lastError then log('frame error '..tostring(err));lastError=err end
  end
end
optional(readInputs)
local online=ac.OnlineEvent(wireLayout(),function(sender,m)
  local ok,err=pcall(receive,sender,m)
  if not ok and err~=lastError then log('receive error '..tostring(err));lastError=err end
end,ac.SharedNamespace.CarScript)
ac.onRelease(function()
  clear('unload')
  if settings then pcall(function() settings.input=0 end) end
  if worker and worker.terminate then pcall(function() worker.terminate() end) end
end)
log('ready strap=+80% vsHF9 reel=6m break=load-only pull=progressive throttle=3s lock='..tostring(available(physics.setWheelAngularVelocity))..' sid='..tostring(me.sessionID)..' addForce='..tostring(available(physics.addForce))..
    ' ballast='..tostring(available(physics.setCarBallast))..' restrictor='..tostring(available(physics.setCarRestrictor))..
    ' blowTyres='..tostring(available(physics.blowTyres))..' worker='..tostring(available(physics.startPhysicsWorker)))
