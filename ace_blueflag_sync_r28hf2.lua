-- ACE Blueflag Patrol | R28-HF2 | CSP online script. Test sessions only.
-- One client per player. Each copy changes only its own car. No commands from chat or driver names.
local me=ac.getCar(0)
local reset=me.resetCounter
local saved,entries,seen,spent={},{},{},{}
local clock,check,active=0,nil,false
local function log(s) ac.log('[ACE-TRAP HF2] '..s) end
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
local function wireLayout()
  local s=ac.StructItem
  return {s.key('ACE.Blueflag.R28.HF1'), seq=s.uint16(),flags=s.uint8(),voice=s.uint8(),cue=s.uint16(),
    mode=s.uint8(),age=s.uint8(),target=s.uint16(),wheel=s.uint8(),capture=s.uint16(),ms=s.uint16(),mm=s.uint16()}
end
local function newer(seq,old)
  if not old then return true end
  local d=(seq-old)%65536
  return d>0 and d<32768
end
  -- Force in N, distance in m. The 4 m travel limit is independent of sample rate.
  local function lineLoad(rest,length,rate,dt)
    if length>4 or length~=length or rate~=rate or rest~=rest then return 0,rest,true end
    rest=math.max(.83,math.min(3.45,rest))
    local stretch=math.max(0,length-rest)
    -- Controlled payout under tension. No impulse from a noisy velocity sample.
    local feed=math.min(1.6,math.max(0,rate),math.max(0,(stretch-.15)*8))
    rest=math.min(3.45,rest+feed*math.max(0,math.min(.05,dt)))
    local e=math.max(0,length-rest)
    local f=18500*e+2350*math.min(1,e/.10)*math.max(-2,math.min(3,rate-feed))
    return math.max(0,math.min(8200,f)),rest,false
  end
-- A per-tick worker keeps continuous loads independent of the client's render rate.
-- Publish the sum and torque-equivalent lever for each of the three possible attachment sites.
local busCode=[[
local bus=ac.connect({ac.StructItem.key('ACE.TRAP.HF2.pull'),
  seq=ac.StructItem.uint32(),alive=ac.StructItem.uint32(),running=ac.StructItem.uint8(),
  front=ac.StructItem.vec3(),rearL=ac.StructItem.vec3(),rearR=ac.StructItem.vec3(),
  a=ac.StructItem.vec3(),b=ac.StructItem.vec3(),c=ac.StructItem.vec3()
},false,ac.SharedNamespace.ServerScript)
]]
local bus=ac.connect({ac.StructItem.key('ACE.TRAP.HF2.pull'),
  seq=ac.StructItem.uint32(),alive=ac.StructItem.uint32(),running=ac.StructItem.uint8(),
  front=ac.StructItem.vec3(),rearL=ac.StructItem.vec3(),rearR=ac.StructItem.vec3(),
  a=ac.StructItem.vec3(),b=ac.StructItem.vec3(),c=ac.StructItem.vec3()
},false,ac.SharedNamespace.ServerScript)
bus.running=0;bus.seq=0;bus.alive=0
local workerCode=busCode..[[
local last,age=0,0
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
  if seq~=bus.seq or bus.running==0 then return end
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
local function dispatch(points,forces,dt)
  if not next(forces) or not available(physics.addForce) then stop();return end
  start()
  if alive~=bus.alive then alive=bus.alive;quiet=0 else quiet=quiet+dt end
  local path=alive>0 and quiet<.08 and 'worker' or 'frame'
  if path~=lastPath then lastPath=path;log('force path='..path) end
  if path=='worker' then
    local n=(bus.seq+2)%2147483646
    bus.seq=n-1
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
  return ac.connect({s.key('ACE.Blueflag.HF2.state.'..index),valid=s.uint8(),sid=s.uint16(),
      seq=s.uint16(),ageMs=s.uint16(),flags=s.uint8(),mode=s.uint8(),age=s.uint8(),target=s.uint16(),
      wheel=s.uint8(),capture=s.uint16(),ms=s.uint16(),mm=s.uint16()},false,ac.SharedNamespace.CarScript)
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
  if m.mode~=3 or m.target==0 or m.capture==0 or m.ms>5000 or m.mm<830 or m.mm>3450
     or math.floor(m.flags/8)%2~=1 or (m.wheel~=2 and m.wheel~=3)
     or (sender.index~=0 and m.target~=me.sessionID+1) then drop(id,'state');return end
  local e=entries[id]
  if e and (e.capture~=m.capture or e.src~=sender.index or e.wheel~=m.wheel or e.sid~=m.target-1) then
    drop(id,'changed');e=nil
  end
  if e and m.ms<e.ms then return end
  if not e then
    local t
    if sender.index~=0 then t=me
    else
      for i=1,sim.carsCount-1 do
        local c=ac.getCar(i)
        if c and c.sessionID==m.target-1 and c.isConnected~=false then t=c;break end
      end
    end
    if not t or t.index==sender.index or not t.wheels[m.wheel] or t.isConnected==false then return end
    if t.look:dot(sender.look)<.55 then return end
    local wheel=t.wheels[m.wheel]
    local offset=wheel.position-sender.position
    if offset:length()>8 or offset:dot(sender.look)<0 then return end
    local key=table.concat({m.capture,t.sessionID,m.wheel},'/')
    e={src=sender.index,id=id,target=t.index,sid=t.sessionID,wheel=m.wheel,key=key,capture=m.capture,
      elapsed=0,sr=sender.resetCounter,tr=t.resetCounter}
    local a,b,p,q=pointsOf(e)
    if not a or (q-p):length()>4 or (q-p):length()<.0001 then return end
    entries[id]=e
    log('catch src='..id..' target='..e.sid..' wheel='..e.wheel..' capture='..e.capture..' local='..me.sessionID)
  end
  e.last=clock;e.paid=m.mm/1000;e.ms=m.ms
end
local function puncture(e,w)
  if e.target~=0 then return end
  if e.confirm and clock>=e.confirm then
    log('wheel='..e.wheel..' isBlown='..tostring(w.isBlown)..(w.isBlown and ' OK' or ' UNCONFIRMED'))
    e.confirm=nil
  end
  if spent[e.id]==e.key or e.ms~=5000 or e.elapsed+1e-8<5 then return end
  spent[e.id]=e.key
  if w.isBlown then log('wheel already blown');return end
  local ok,r=pcall(physics.blowTyres,0,e.wheel)
  log('wheel='..e.wheel..' hold=5000ms '..(ok and r~=false and 'blowTyres requested' or 'blowTyres failed '..tostring(r)))
  if ok and r~=false then e.confirm=clock+.25 end
end
local function frame(dt)
  local points,forces={},{}
  local loaded=false
  for id,e in pairs(entries) do
    local a,b,p,q,w=pointsOf(e)
    if not a then drop(id,'car/reset')
    elseif clock-e.last>1.10 then drop(id,'timeout')
    else
      local d=q-p
      local length=d:length()
      if length>4 or length<.0001 or length~=length then drop(id,'travel')
      else
        local dir=d/length
        local f,paid,snap=lineLoad(e.paid,length,(b.velocity-a.velocity):dot(dir),dt)
        if snap then drop(id,'invalid')
        else
          e.elapsed=e.elapsed+dt
          e.paid=paid
          if e.target==0 then loaded=true end
          puncture(e,w)
          if f>0 then
            local site=e.src==0 and 1 or e.wheel
            local t=me.transform
            local rel=(site==1 and p or q)-t.position
            points[site]=vec3(rel:dot(t.side),rel:dot(t.up),rel:dot(t.look))
            f=f*math.min(1,e.elapsed/.18)
            forces[site]=(forces[site] or vec3())+dir*(site==1 and f or -f)
            if not e.pullLogged and f>50 then
              e.pullLogged=true
              log(string.format('pull requested N=%.0f length=%.3f role=%s',f,length,site==1 and 'source' or 'target'))
            end
          end
        end
      end
    end
  end
  setPenalty(loaded)
  verify()
  local total=0
  for _,v in pairs(forces) do total=total+v:length() end
  if total>8200 then for k,v in pairs(forces) do forces[k]=v*(8200/total) end end
  dispatch(points,forces,dt)
end
local lastError
function script.frameBegin(dt,gameDT)
  local sim=ac.getSim()
  if me.resetCounter~=reset or sim.isInMainMenu or sim.isReplayActive or me.isConnected==false then
    reset=me.resetCounter
    if active or next(entries) or next(slots) then clear('reset/menu') end
    return
  end
  dt=gameDT or dt
  if dt<=0 or sim.isPaused then stop();return end
  clock=clock+dt
  optional(tickSlots)
  for id,r in pairs(seen) do
    local c=ac.getCar(r.index)
    if not c or not c.isConnected or c.sessionID~=id then seen[id]=nil;spent[id]=nil;drop(id,'disconnect') end
  end
  if not next(entries) then
    stop()
    setPenalty(false);verify()
    return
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
log('ready sid='..tostring(me.sessionID)..' addForce='..tostring(available(physics.addForce))..
    ' ballast='..tostring(available(physics.setCarBallast))..' restrictor='..tostring(available(physics.setCarRestrictor))..
    ' blowTyres='..tostring(available(physics.blowTyres))..' worker='..tostring(available(physics.startPhysicsWorker)))
