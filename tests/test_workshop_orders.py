from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [(ROOT / name).read_text(encoding='utf-8') for name in (
    'GroupFinder.lua', 'Workshop.lua', 'WorkshopRecipes.lua', 'WorkshopOrders.lua')]


def client(name, embedded=False):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().player = name
    lua.globals().embedded = embedded
    lua.execute('''
        now=1700000000; clock=100; outgoing={}; timers={}; frames={}; notices={}; handlers={}
        OldKraken={DB={settings={}},UIStyle={
            Colors={brandGold={0.88,0.69,0.32,1}},
            Button=function(button,variant) button.variant=variant end,
            Window=function() end,Dropdown=function() end,Input=function() end,
        }}
        if embedded then
            OldKraken.UIHub={pages={}}
            function OldKraken.UIHub:RegisterPage(key,title,shortcut,create)
                self.pages[key]={title=title,create=create}
            end
            function OldKraken.UIHub:ShowPage(key)
                local page=self.pages[key]; assert(page,'missing Hub page '..key)
                if not page.frame then page.frame=page.create(CreateFrame('Frame')) end
                self.currentPage=key; page.frame:Show(); return page.frame
            end
        end
        OldKraken.listeners={}
        function OldKraken:On(name,fn) self.listeners[name]=self.listeners[name] or {}; table.insert(self.listeners[name],fn) end
        function OldKraken:Fire(name,...) notices[#notices+1]={name,...}; for _,fn in ipairs(self.listeners[name] or {}) do fn(...) end end
        function print(...) end
        function UnitName() return player,'Mon' end
        function GetGuildInfo() return 'Guild' end
        function GetRealmName() return 'Realm' end
        function GetServerTime() return now end
        function GetTime() return clock end
        function date() return 'date' end
        function GetProfessions() return 1 end
        function GetProfessionInfo() return 'Alchemy',nil,50,300,nil,nil,171 end
        local TEST_RECIPE_NAMES={[9001]='Manual potion',[9002]='Late potion',[9003]='Security potion',[9004]='Relay potion',[9005]='Embedded potion',[9101]='Profession check',[9102]='item:98765',[9201]='Drafted item',[9202]='Ready to publish'}
        C_TradeSkillUI={GetRecipeOutputItemData=function(id) local n=TEST_RECIPE_NAMES[id]; if n then return {hyperlink='['..n..']'} end end}
        UIParent={}; UISpecialFrames={}; StaticPopupDialogs={}
        function StaticPopup_Show(name,a,b,callback)
            popup={callback=callback,GetFrameStrata=function() return 'DIALOG' end,SetFrameStrata=function() end,HookScript=function() end}
            return popup
        end
        function UIDropDownMenu_SetWidth() end
        function UIDropDownMenu_SetText(f,text) f.text=text end
        function UIDropDownMenu_Initialize(f,fn) f.dropdown=fn end
        function UIDropDownMenu_CreateInfo() return {} end
        function UIDropDownMenu_AddButton(item,level) item.level=level or 1; choices[#choices+1]=item end
        function CloseDropDownMenus() dropdownClosed=(dropdownClosed or 0)+1 end
        function selectOption(frame,value)
            choices={}; frame.dropdown(frame,1)
            for _,item in ipairs(choices) do if item.value==value then item.func(); return end end
            error('missing option '..tostring(value))
        end
        local methods={}
        function methods:SetSize(width,height) self.width=width; self.height=height end
        function methods:SetPoint(...) local pts=rawget(self,'anchorPoints'); if not pts then pts={}; self.anchorPoints=pts end; pts[#pts+1]={...} end
        function methods:SetScript(k,fn) self.scripts[k]=fn end
        function methods:RegisterEvent(event) self.events[event]=true end
        function methods:SetText(text) self.text=text; if self.scripts.OnTextChanged then self.scripts.OnTextChanged(self) end end
        function methods:GetText() return self.text or '' end
        function methods:GetParent() return self.parent end
        function methods:Show() self.shown=true end
        function methods:Hide() self.shown=false end
        function methods:SetShown(v) self.shown=v end
        function methods:IsShown() return self.shown end
        function methods:IsVisible()
            local cur = self
            while type(cur) == 'table' do
                if cur == self and not cur.shown then return false end
                if cur ~= self and cur.shown == false then return false end
                cur = cur.parent
            end
            return true
        end
        function methods:GetStringHeight() return 10 end
        function methods:CreateFontString() return CreateFrame() end
        function methods:CreateTexture() return CreateFrame() end
        function methods:GetFontString() return CreateFrame() end
        function methods:Enable() self.enabled=true end
        function methods:Disable() self.enabled=false end
        local meta={__index=function(_,k) if k=='TitleText' then return nil end; return methods[k] or function() end end}
        function CreateFrame(_,name,parent)
            local f=setmetatable({scripts={},events={},parent=parent},meta)
            if name then _G[name]=f end
            frames[#frames+1]=f; return f
        end
        function click(text)
            for _,f in ipairs(frames) do if f.text==text and f.scripts.OnClick and f.shown~=false then f.scripts.OnClick(f); return end end
            error('button not found: '..text)
        end
        function pickOrderRecipe(form, name, prof, itemId, recipeId)
            local p = prof or 171
            local rid = recipeId or 9001
            local iid = itemId or 0
            local imported = OldKraken.WorkshopRecipes and OldKraken.WorkshopRecipes.ImportSnapshot
                and OldKraken.WorkshopRecipes:ImportSnapshot('Helper Crafter', {{recipe=rid, item=iid, profession=p, seen=now, name=name, product=name}})
            if not imported then
                local scope = OldKraken.DB.workshop.guilds['Realm\\001Guild']
                scope.recipes['Helper Crafter'] = scope.recipes['Helper Crafter'] or {}
                scope.recipes['Helper Crafter'][rid] = {recipe=rid, item=iid, profession=p, seen=now, name=name, product=name}
            end
            OldKraken:Fire('INITIALIZED', OldKraken.DB)
            form.item.scripts.OnClick(form.item)
            for _, row in ipairs(frames) do
                if type(row.entry)=='table' and type(row.entry.record)=='table' and row.entry.record.recipe==rid and row.scripts.OnClick then
                    row.scripts.OnClick(row)
                    return
                end
            end
            error('recipe row not found: '..tostring(rid))
        end
        C_Timer={NewTicker=function(_,fn) timers[#timers+1]=fn end}
        OldKraken.Communication={queue={}}
        function OldKraken.Communication:RegisterHandler(kind,fn) handlers[kind]=fn end
        function OldKraken.Communication:SendProtocol(kind,payload) outgoing[#outgoing+1]={kind,payload}; return true end
    ''')
    for source in SOURCES:
        lua.execute(source)
    lua.execute('for _,f in ipairs(frames) do if f.events.PLAYER_LOGIN then f.scripts.OnEvent(f,"PLAYER_LOGIN") end end')
    return lua


def tick(lua):
    lua.execute('clock=clock+4; for _,f in ipairs(timers) do f() end')


def restart(lua):
    lua.execute('''
        saved=OldKraken.DB; OldKraken={DB=saved,UIStyle={Button=function() end,Window=function() end,Dropdown=function() end,Input=function() end}}
        function OldKraken:On() end; function OldKraken:Fire(...) notices[#notices+1]={...} end
        OldKraken.Communication={queue={}}; function OldKraken.Communication:RegisterHandler(kind,fn) handlers[kind]=fn end
        function OldKraken.Communication:SendProtocol(kind,payload) outgoing[#outgoing+1]={kind,payload}; return true end
        frames={}; timers={}; handlers={}; outgoing={}
    ''')
    for source in SOURCES:
        lua.execute(source)
    lua.execute('for _,f in ipairs(frames) do if f.events.PLAYER_LOGIN then f.scripts.OnEvent(f,"PLAYER_LOGIN") end end')


def flush(sender, recipient, repeat=False):
    outgoing = sender.globals().outgoing
    packets = [(outgoing[i][1], outgoing[i][2]) for i in range(1, len(outgoing)+1)]
    sender.execute('outgoing={}')
    handlers = recipient.globals().handlers
    for kind, payload in packets * (2 if repeat else 1):
        handler = handlers[kind]
        if handler:
            handler(sender.globals().player + ' Mon', 'GUILD', payload)


def test_orders():
    alice, bob = client('Alice'), client('Bob')
    tick(alice); tick(bob)
    alice.execute('''
        OldKraken.WorkshopOrders:Show(); local f=OldKrakenWorkshopOrdersFrame
        pickOrderRecipe(f.orderForm,'Manual potion',171,0,9001); click('Опублікувати')
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        for k,v in pairs(s.orderOwners['Alice Mon']) do orderKey=k; order=v end
        assert(order and order.profession==171 and order.status=='open')
    ''')
    bob.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        s.recipes['Bob Mon']={[9001]={recipe=9001,item=0,profession=171,seen=now,name='Manual potion',product='Manual potion'},[9002]={recipe=9002,item=0,profession=171,seen=now,name='Late potion',product='Late potion'}}
    ''')
    tick(alice); flush(alice, bob, True)


    bob.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; for k,v in pairs(s.orderObserved) do orderKey=k; order=v end
        assert(order and order.item=='Manual potion')
        local n=0; for _,e in ipairs(notices) do if e[1]=='WORKSHOP_ORDER_NOTICE' and e[2]=='Нове замовлення: Manual potion' then n=n+1 end end; assert(n==1)
        OldKraken.WorkshopOrders:Show(); selectOption(OldKrakenOrdersView,'available')
        click('Запропонувати допомогу')
    ''')
    tick(bob); flush(bob, alice, True); tick(alice); flush(alice, bob)
    alice.execute('''
        assert(order.candidates['Bob Mon']); OldKraken.WorkshopOrders:Show(orderKey)
        local b=OldKrakenWorkshopOrdersFrame.candidates[1].choose; b.scripts.OnClick(b)
    ''')
    tick(alice); flush(alice, bob)
    bob.execute('assert(order.status=="open"); for k,v in pairs(OldKraken.DB.workshop.guilds["Realm\\001Guild"].orderObserved) do order=v end; assert(order.status=="assigned"); local p=OldKraken.DB.workshop.guilds["Realm\\001Guild"].orderIntents["Bob Mon"][orderKey]; assert(not p,"pending: "..(p and p.action or "none"))')
    bob.execute("selectOption(OldKrakenOrdersView,'all'); OldKraken.WorkshopOrders:Show(orderKey); local b=OldKrakenWorkshopOrdersFrame.delivered; b.scripts.OnClick(b); local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(s.orderIntents['Bob Mon'][orderKey] and s.orderIntents['Bob Mon'][orderKey].action=='delivered', 'delivery intent missing')")
    tick(bob); flush(bob, alice, True); tick(alice); flush(alice, bob)
    alice.execute("assert(order.status=='delivered', 'status before finish: '..order.status); OldKraken.WorkshopOrders:Show(orderKey); local b=OldKrakenWorkshopOrdersFrame.finish; b.scripts.OnClick(b); assert(order.status=='done', 'status after finish: '..order.status)")
    tick(alice); flush(alice, bob)
    bob.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(not s.orderObserved[orderKey] and s.orderDeletes[orderKey])
        s.recipes['Bob Mon'][456]={recipe=456,item=0,profession=171,seen=now,name='Test',product=''}
        assert(OldKraken.WorkshopRecipes:Knows(987,456)); assert(#OldKraken.WorkshopRecipes:FindMasters(987,456)==1)
    ''')
    alice.execute('''
        local f=OldKrakenWorkshopOrdersFrame; pickOrderRecipe(f.orderForm,'Late potion',171,0,9002)
        click('Опублікувати')
        for k,v in pairs(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['Alice Mon']) do if v.item=='Late potion' then orderKey=k; order=v end end
    ''')
    tick(alice); flush(alice, bob)
    bob.execute("OldKraken.WorkshopOrders:Show(); selectOption(OldKrakenOrdersView,'all'); click('Запропонувати допомогу')")
    tick(bob); flush(bob, alice); tick(alice); flush(alice, bob)
    alice.execute("OldKraken.WorkshopOrders:Show(orderKey); local b=OldKrakenWorkshopOrdersFrame.candidates[1].choose; b.scripts.OnClick(b); assert(order.status=='assigned'); now=now+86401")
    tick(alice); flush(alice, bob)
    alice.execute('''
        saved=OldKraken.DB; OldKraken={DB=saved,UIStyle={Button=function() end,Window=function() end,Dropdown=function() end,Input=function() end}}
        function OldKraken:On() end; function OldKraken:Fire() end
        OldKraken.Communication={queue={}}; function OldKraken.Communication:RegisterHandler(kind,fn) handlers[kind]=fn end
        function OldKraken.Communication:SendProtocol(kind,payload) outgoing[#outgoing+1]={kind,payload}; return true end
        frames={}; timers={}; handlers={}
    ''')
    for source in SOURCES:
        alice.execute(source)
    alice.execute('''
        for _,f in ipairs(frames) do if f.events.PLAYER_LOGIN then f.scripts.OnEvent(f,'PLAYER_LOGIN') end end
        local restored=OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['Alice Mon'][orderKey]
        assert(not restored and OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderDeletes[orderKey])
    ''')


def test_relayed_actions_cannot_impersonate_worker():
    alice = client('Alice')
    tick(alice)
    alice.execute('''
        OldKraken.WorkshopOrders:Show()
        local f=OldKrakenWorkshopOrdersFrame
        pickOrderRecipe(f.orderForm,'Security potion',171,0,9003)
        click('Опублікувати')
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        for k,v in pairs(s.orderOwners['Alice Mon']) do orderKey=k; order=v end
        assert(order and order.status=='open')
        order.reward=5

        handlers.WOREQ('Bob Mon','GUILD',OldKraken.GroupFinder._pack({order.owner,order.id,'offer','1','0'}))
        OldKraken.WorkshopOrders:Show(orderKey)
        local choose=OldKrakenWorkshopOrdersFrame.candidates[1].choose
        choose.scripts.OnClick(choose)
        assert(order.status=='assigned' and order.worker=='Bob Mon')
        assignment=order.assignment
        revision=order.rev
        wasCandidate=order.candidates['Bob Mon']
        paid=order.paidByWorker or 0

        local forgedAction=OldKraken.GroupFinder._pack({order.owner,order.id,'Bob Mon','withdraw','99',assignment})
        handlers.WOACT('Mallory Mon','GUILD',forgedAction)
        assert(order.status=='assigned' and order.worker=='Bob Mon' and order.rev==revision)
        assert(order.candidates['Bob Mon']==wasCandidate)

        local forgedPayment=OldKraken.GroupFinder._pack({order.owner,order.id,'Bob Mon',assignment,'1000'})
        handlers.WOPAYR('Mallory Mon','GUILD',forgedPayment)
        assert((order.paidByWorker or 0)==paid and order.rev==revision, 'forged relay payment changed order state')

        handlers.WOPAY('Bob Mon','GUILD',OldKraken.GroupFinder._pack({order.owner,order.id,assignment,'1000'}))
        assert(order.paidByWorker==1000 and order.rev==revision+1, 'direct worker payment was not applied')
    ''')
    carol = client('Carol')
    carol.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        handlers.WOREQ('Bob Mon','GUILD',OldKraken.GroupFinder._pack({'Alice Mon','order-id','offer','1','0'}))
        handlers.WOPAY('Bob Mon','GUILD',OldKraken.GroupFinder._pack({'Alice Mon','order-id','1','1000'}))
        assert(next(s.orderActionRelays)==nil and next(s.orderPaymentRelays)==nil)
    ''')


def test_incomplete_profession_scan():
    lua = client('Tester')
    tick(lua)
    lua.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; savedTimestamp=s.records['Tester Mon'].timestamp
        function GetProfessionInfo() return 'Blacksmithing',nil,50,300,nil,nil,164 end
        now=now+90000; clock=clock+90
    ''')
    tick(lua)
    lua.execute('''
        local r=OldKraken.DB.workshop.guilds['Realm\\001Guild'].records['Tester Mon']
        assert(r.timestamp==savedTimestamp and r.list[1].id==171)
    ''')


def test_partial_recipe_scan_retains_records():
    lua = client('Tester')
    lua.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        s.recipes['Tester Mon'][456]={recipe=456,item=987,profession=171,seen=now,name='Test',product=''}
        C_TradeSkillUI={
            IsTradeSkillLinked=function() return false end, IsTradeSkillGuild=function() return false end,
            IsNPCCrafting=function() return false end, GetBaseProfessionInfo=function() return {professionID=171} end,
            GetAllRecipeIDs=function() return {456} end, GetRecipeInfo=function() return {learned=false} end,
        }
        for _,f in ipairs(frames) do if f.events.TRADE_SKILL_SHOW then f.scripts.OnEvent(f,'TRADE_SKILL_SHOW') end end
    ''')
    tick(lua)
    lua.execute("assert(OldKraken.DB.workshop.guilds['Realm\\001Guild'].recipes['Tester Mon'][456])")


def test_order_relay_and_owner_authority():
    alice, bob, carol, dave = (client(name) for name in ('Alice', 'Bob', 'Carol', 'Dave'))
    tick(alice); tick(bob)
    alice.execute('''
        OldKraken.WorkshopOrders:Show(); pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm,'Relay potion',171,0,9004)
        click('Опублікувати')
        for k,v in pairs(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['Alice Mon']) do orderKey=k; order=v end
    ''')
    tick(alice); flush(alice, bob)
    bob.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        for k,v in pairs(s.orderObserved) do orderKey=k; order=v end
        assert(order and not order.relayed and s.orderRelays[orderKey])
    ''')
    bob.execute('clock=clock+40')
    tick(carol); flush(carol, bob); bob.execute('clock=clock+20'); tick(bob); flush(bob, carol, True)
    carol.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        s.recipes['Carol Mon']={[9004]={recipe=9004,item=0,profession=171,seen=now,name='Relay potion',product='Relay potion'}}
        for k,v in pairs(s.orderObserved) do orderKey=k; order=v end
        assert(order and order.item=='Relay potion' and order.relayed and order.ownerRev==0)
        assert(not s.orderRelays[orderKey])
        OldKraken.WorkshopOrders:Show(orderKey); assert(OldKrakenWorkshopOrdersFrame.details.text:find('через гільдію'))
        for _,row in ipairs(OldKrakenWorkshopOrdersFrame.orderRows) do if row.entryKey==orderKey then assert(not row.delete:IsShown()) end end
        click('Запропонувати допомогу')
        assert(s.orderIntents['Carol Mon'][orderKey])
    ''')
    restart(carol); restart(bob)
    carol.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(s.orderObserved[orderKey].relayed)
        assert(s.orderIntents['Carol Mon'][orderKey] and not s.orderRelays[orderKey])
    ''')
    bob.execute("assert(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderRelays[orderKey])")
    tick(dave); flush(dave, carol); tick(carol); flush(carol, dave)
    dave.execute("assert(next(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderObserved)==nil)")
    # A relay may carry a forged higher revision; the owner's next direct snapshot wins.
    bob.execute('''
        local p=OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderRelays[orderKey]
        local f=OldKraken.GroupFinder._unpackFields(p,80); f[3]='999'; fake=OldKraken.GroupFinder._pack(f)
        f[7]='Forged item'; forged=OldKraken.GroupFinder._pack(f); direct=p
    ''')
    eve=client('Eve')
    eve.globals().handlers['WORELAY']('Bob Mon','GUILD',bob.globals().forged)
    eve.globals().handlers['WORDER']('Alice Mon','GUILD',bob.globals().direct)
    eve.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; local o; for _,v in pairs(s.orderObserved) do o=v end; assert(o and o.item=='Relay potion' and o.rev==1 and not o.relayed)")
    carol.globals().handlers['WORELAY']('Bob Mon', 'GUILD', bob.globals().fake)
    carol.execute("assert(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderObserved[orderKey].rev==999)")
    carol.execute('clock=clock+180')
    tick(carol); flush(carol, alice, True); tick(alice)
    alice.execute('''
        for _,packet in ipairs(outgoing) do if packet[1]=='WORDER' then
            local f=OldKraken.GroupFinder._unpackFields(packet[2],80); f[3]='1000'; spoofedAck=OldKraken.GroupFinder._pack(f)
        end end
        assert(spoofedAck)
    ''')
    carol.globals().handlers['WORELAY']('Bob Mon','GUILD',alice.globals().spoofedAck)
    carol.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(s.orderObserved[orderKey].rev==1000 and s.orderIntents['Carol Mon'][orderKey])")
    flush(alice, carol)
    carol.execute('''
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; local o=s.orderObserved[orderKey]
        assert(o.rev==2 and not o.relayed and o.candidates['Carol Mon'])
        assert(not s.orderIntents['Carol Mon'][orderKey] and s.orderRelays[orderKey])
    ''')
    # Cancellation removes the full record and sends an owner-authenticated marker.
    alice.execute("OldKraken.WorkshopOrders:Show(orderKey); local b=OldKrakenWorkshopOrdersFrame.cancel; b.scripts.OnClick(b); assert(order.status=='cancelled')")
    tick(alice); flush(alice, bob)
    bob.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(not s.orderObserved[orderKey] and s.orderDeletes[orderKey]); OldKraken.WorkshopOrders:Show(); for _,row in ipairs(OldKrakenWorkshopOrdersFrame.orderRows) do assert(row.entryKey~=orderKey) end")
    restart(alice); restart(bob)
    alice.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(not s.orderOwners['Alice Mon'][orderKey] and s.orderDeletes[orderKey])")
    bob.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(not s.orderObserved[orderKey] and s.orderDeletes[orderKey])")
    tick(alice); flush(alice,dave)
    dave.globals().orderKey=alice.globals().orderKey
    dave.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(not s.orderObserved[orderKey] and s.orderDeletes[orderKey])")


def test_active_order_visibility():
    for is_embedded in (False, True):
        lua = client('Alice', embedded=is_embedded)
        tick(lua)
        lua.execute('''
            OldKraken.WorkshopOrders:Show()
            win = embedded and OldKraken.UIHub.pages.workshop.frame.ordersView or OldKrakenWorkshopOrdersFrame
            local scope=OldKraken.DB.workshop.guilds['Realm\\001Guild']
            local own=scope.orderOwners['Alice Mon']
            local function add(k, status, due)
                own['Alice Mon\\001'..k]={owner='Alice Mon',id=k,rev=1,created=now,deadline=due,profession=171,
                    item=k,itemID=0,recipeID=0,quantity=1,reward=0,rewardSilver=0,
                    materials='customer',note='',status=status,candidates={},acks={}}
            end
            add('open','open',now+30)
            add('assigned','assigned',now+60)
            add('delivered','delivered',now-10)
            add('expired','open',now-1)
            add('done','done',now+60)
            add('cancelled','cancelled',now+60)
            function hasRow(key)
                for _,row in ipairs(win.orderRows) do if row:IsShown() and row.entryKey=='Alice Mon\\001'..key then return true end end
                return false
            end
            OldKraken.WorkshopOrders:Show()
            assert(hasRow('open') and hasRow('assigned') and hasRow('delivered'))
            assert(not hasRow('expired') and not hasRow('done') and not hasRow('cancelled'))
            selectOption(OldKrakenOrdersStatus,'open'); assert(hasRow('open') and not hasRow('assigned'))
            selectOption(OldKrakenOrdersStatus,'all')
            now=now+31; clock=clock+31
            for _,fn in ipairs(timers) do fn() end
            assert(not hasRow('open') and hasRow('assigned') and hasRow('delivered'))
            for _,id in ipairs({'expired','done','cancelled','open'}) do
                local k='Alice Mon\\001'..id
                assert(not own[k] and scope.orderDeletes[k])
            end
        ''')


def test_embedded_orders():
    lua = client('Cara', embedded=True)
    tick(lua)
    lua.execute('''
        OldKraken.WorkshopOrders:Show()
        local workshop=OldKraken.UIHub.pages.workshop.frame
        assert(OldKraken.UIHub.currentPage=='workshop')
        assert(workshop.ordersView and workshop.ordersView:IsShown())
        assert(workshop.ordersView.width==900 and workshop.ordersView.height==608)
        assert(not workshop.professionView:IsShown())
        assert((type(workshop.tabBar)=='table' and workshop.tabBar.activeKey=='orders') or (workshop.ordersTab.activeBar:IsShown() and not workshop.professionTab.activeBar:IsShown()))
        assert(not OldKrakenWorkshopOrdersFrame, 'embedded orders created a separate window')
        assert(workshop.newOrder:IsShown())
        assert(workshop.newOrder.parent==workshop.ordersView, 'new-order button is not attached to the orders panel')
        assert(workshop.newOrder.variant=='primary', 'new-order action is not styled as primary')
        workshop.professionTab.scripts.OnClick(workshop.professionTab)
        assert(workshop.professionView:IsShown() and not workshop.ordersView:IsShown())
        assert((type(workshop.tabBar)=='table' and workshop.tabBar.activeKey=='professions') or (workshop.professionTab.activeBar:IsShown() and not workshop.ordersTab.activeBar:IsShown()))
        workshop.ordersTab.scripts.OnClick(workshop.ordersTab)
        assert(workshop.ordersView:IsShown() and not workshop.professionView:IsShown())
        workshop.newOrder.scripts.OnClick(workshop.newOrder)
        local form=workshop.ordersView.createForm
        assert(form:IsShown(), 'new-order form did not open modally')
        assert(form.width==900 and form.height==480, 'new-order form size mismatch')
        pickOrderRecipe(form,'Embedded potion',171,0,9005)
        click('Опублікувати')
        assert(not form:IsShown(), 'successful order creation did not close the modal')
        local orders=OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['Cara Mon']
        local order; for _,entry in pairs(orders) do order=entry end
        assert(order and order.item=='Embedded potion' and order.status=='open')
        OldKraken.WorkshopOrders:Show(order.id)
        assert((workshop.ordersView.detailTitle and workshop.ordersView.detailTitle.text:find('Embedded potion')) or workshop.ordersView.details.text:find('Embedded potion'))
        assert(not OldKrakenWorkshopOrdersFrame, 'opening an order escaped the Hub')
    ''')
    print('Embedded workshop order checks passed')


def test_bop_filter_reloads_after_item_data():
    lua = client('BopTester', embedded=True)
    tick(lua)
    lua.execute('''
        local cachedBindType = nil
        function GetItemInfo(id)
            if id == 9001 then
                if cachedBindType == nil then return nil end
                return 'Bind Item', nil, 1, 1, 1, '', '', 1, '', 134400, 0, 0, 0, cachedBindType
            elseif id == 9002 then
                return 'Trade Item', nil, 1, 1, 1, '', '', 1, '', 134400, 0, 0, 0, 0
            end
        end
        local scope = OldKraken.DB.workshop.guilds['Realm\\001Guild']
        scope.recipes['Crafter Mon'] = {
            [7001] = {recipe=7001, item=9001, profession=171, seen=GetServerTime(), name='BoP Potion', product='BoP Potion'},
            [7002] = {recipe=7002, item=9002, profession=171, seen=GetServerTime(), name='Trade Potion', product='Trade Potion'},
        }
        OldKraken.Workshop:Show()
        OldKraken.WorkshopRecipes:ShowProfession(171)
        local function drainTimers()
            while #timers > 0 do
                local pending = timers; timers = {}
                for _, t in ipairs(pending) do t() end
            end
        end
        drainTimers()
        local function hasVisibleRecipe(label)
            for _, frame in ipairs(frames) do
                if frame:IsShown() and type(frame.name) == 'table' and frame.name.text == label then return true end
            end
            return false
        end
        assert(hasVisibleRecipe('BoP Potion') and hasVisibleRecipe('Trade Item'))
        cachedBindType = 1
        local fired = false
        for _, frame in ipairs(frames) do
            if frame.scripts and frame.scripts.OnEvent and frame.events and frame.events.GET_ITEM_INFO_RECEIVED then
                frame.scripts.OnEvent(frame, 'GET_ITEM_INFO_RECEIVED', 9001, true)
                fired = true
            end
        end
        drainTimers()
        assert(fired)
        assert(hasVisibleRecipe('Trade Item') and not hasVisibleRecipe('BoP Potion') and not hasVisibleRecipe('Bind Item'),
            'BoP recipe should be hidden after GET_ITEM_INFO_RECEIVED loads bindType=1')
    ''')


def test_open_create_form_preferred_profession_and_back():
    lua = client('Alice', embedded=True)
    tick(lua)
    lua.execute('''
        OldKraken.UIStyle.PanelFrame = OldKraken.UIStyle.PanelFrame or function(parent) return CreateFrame('Frame', nil, parent) end
        OldKraken.UIStyle.Chip = OldKraken.UIStyle.Chip or function(parent, label)
            local b = CreateFrame('Button', nil, parent)
            b:SetText(label or '')
            function b:SetActive(v) self.active = v end
            return b
        end
        local hub = OldKraken.UIHub:ShowPage('workshop')
        OldKraken.Workshop:Show('orders')
        local ordersWin = OldKraken.UIHub.pages.workshop.frame.ordersView
        -- Seed a stale Enchanting (333) draft first
        OldKraken.WorkshopOrders:OpenCreateForm(333)
        local form = ordersWin.orderForm
        form.item:SetText('Enchant 2H Weapon - Impact')
        assert(ordersWin.professionMenu.text == 'Зачарування')

        local returned = 0
        OldKraken.WorkshopOrders:Show()
        assert(OldKraken.WorkshopOrders:OpenCreateForm(171, function() returned = returned + 1 end))
        assert(ordersWin.professionMenu.text == 'Алхімія', 'expected Alchemy preselected')
        assert(form.item:GetText() == '', 'stale Enchanting item must be cleared when switching profession')
        OldKraken.Workshop:Back()
        assert(returned == 1, 'Back must invoke onBack callback to return to caller')
    ''')


def test_create_order_preview_crafters_update_isolation():
    lua = client('Alice', embedded=True)
    tick(lua)
    lua.execute('''
        OldKraken.UIStyle.PanelFrame = OldKraken.UIStyle.PanelFrame or function(parent) return CreateFrame('Frame', nil, parent) end
        OldKraken.UIStyle.Chip = OldKraken.UIStyle.Chip or function(parent, label)
            local b = CreateFrame('Button', nil, parent)
            b:SetText(label or '')
            function b:SetActive(v) self.active = v end
            return b
        end
        local hub = OldKraken.UIHub:ShowPage('workshop')
        OldKraken.Workshop:Show('orders')
        local ordersWin = OldKraken.UIHub.pages.workshop.frame.ordersView
        OldKraken.WorkshopOrders:OpenCreateForm(171)
        local form = ordersWin.orderForm

        local findCalls = 0
        local mockMasters = {{name='Bob', seen=100}, {name='Carol', seen=100}}
        OldKraken.WorkshopRecipes.FindMasters = function(self, itemID, recipeID)
            findCalls = findCalls + 1
            local out = {}
            for _, m in ipairs(mockMasters) do out[#out + 1] = m end
            return out
        end
        OldKraken.WorkshopRecipes.Choose = function(self, cb)
            cb({item=9101, recipe=7101, profession=171, name='Mana Potion', product='Mana Potion'}, 'Bob')
        end
        C_TradeSkillUI = C_TradeSkillUI or {}
        local origGetRecipeSchematic = C_TradeSkillUI.GetRecipeSchematic
        C_TradeSkillUI.GetRecipeSchematic = function(rid)
            if rid == 7101 then
                return {quantityMin=1, reagentSlotSchematics={{quantityRequired=2, reagents={{itemID=2001}}}}}
            end
            return origGetRecipeSchematic and origGetRecipeSchematic(rid) or nil
        end
        local carolOnline = false
        OldKraken.WorkshopRecipes.GetRosterPresentation = function()
            return {Bob=true, Carol=carolOnline, Dan=true}, {}
        end
        _G.__setCarolOnline = function(v) carolOnline = v end

        findCalls = 0
        form.item.scripts.OnClick(form.item)
        assert(findCalls == 1, 'choosing a recipe should query FindMasters once, got ' .. tostring(findCalls))
        assert(form.previewCrafters.text:find('2', 1, true), 'expected 2 crafters in preview')
        assert(form.previewCrafters.text:find('1 онлайн', 1, true), 'expected 1 online crafter in preview')
        assert(form.previewReagentRows[1]:IsShown() and form.previewReagentRows[1].text.text:find('×2', 1, true), 'expected reagent x2')

        form.quantity:SetText('3')
        form.resChips[2].scripts.OnClick(form.resChips[2])
        form.dlChips[2].scripts.OnClick(form.dlChips[2])
        form.note:SetText('pls craft')
        assert(findCalls == 1, 'editing qty/resources/deadline/note must not re-run FindMasters, got ' .. tostring(findCalls))
        assert(form.previewItemTitle.text:find('×3', 1, true), 'expected quantity x3 in preview title')
        assert(form.previewReagentRows[1].text.text:find('×6', 1, true), 'expected scaled reagent x6')
        assert(form.previewNote.text:find('pls craft', 1, true), 'expected note in preview')

        mockMasters[#mockMasters + 1] = {name='Dan', seen=101}
        OldKraken:Fire('WORKSHOP_INDEX_CHANGED')
        assert(findCalls == 2, 'WORKSHOP_INDEX_CHANGED should refresh crafters while createForm is shown')
        assert(form.previewCrafters.text:find('3', 1, true), 'expected 3 crafters after index change')

        if _G.__setCarolOnline then _G.__setCarolOnline(true) end
        for _, frame in ipairs(frames) do
            if frame.scripts and frame.scripts.OnEvent and frame.events and frame.events.GUILD_ROSTER_UPDATE then
                frame.scripts.OnEvent(frame, 'GUILD_ROSTER_UPDATE')
            end
        end
        assert(findCalls == 3, 'GUILD_ROSTER_UPDATE should refresh crafters while createForm is shown')
        assert(form.previewCrafters.text:find('3 онлайн', 1, true), 'expected 3 online crafters after roster update')

        OldKraken.Workshop:Show('orders')
        assert(ordersWin:IsShown() and not ordersWin.createForm:IsShown(), 'orders list should be shown and createForm hidden')
        OldKraken:Fire('WORKSHOP_INDEX_CHANGED')
        for _, frame in ipairs(frames) do
            if frame.scripts and frame.scripts.OnEvent and frame.events and frame.events.GUILD_ROSTER_UPDATE then
                frame.scripts.OnEvent(frame, 'GUILD_ROSTER_UPDATE')
            end
        end
        assert(findCalls == 3, 'hidden createForm must not call FindMasters when orders list is shown, got ' .. tostring(findCalls))

        OldKraken.WorkshopOrders:OpenCreateForm(171)
        assert(ordersWin.createForm:IsVisible(), 'createForm should be visible after OpenCreateForm')
        ordersWin.createForm:GetParent():Hide()
        assert(ordersWin.createForm:IsShown() and not ordersWin.createForm:IsVisible(), 'createForm should stay locally shown but not visible when parent is hidden')
        OldKraken:Fire('WORKSHOP_INDEX_CHANGED')
        for _, frame in ipairs(frames) do
            if frame.scripts and frame.scripts.OnEvent and frame.events and frame.events.GUILD_ROSTER_UPDATE then
                frame.scripts.OnEvent(frame, 'GUILD_ROSTER_UPDATE')
            end
        end
        assert(findCalls == 3, 'createForm under hidden parent must not call FindMasters, got ' .. tostring(findCalls))
    ''')


def test_owner_online_status_and_whisper():
    for is_embedded in (False, True):
        alice = client('Alice', embedded=is_embedded)
        bob = client('Bob')
        dave = client('Dave')
        carol = client('Carol')
        tick(alice); tick(bob); tick(dave); tick(carol)

        # Initially, with no order selected, whisper button must be hidden
        alice.execute('''
            OldKraken.WorkshopOrders:Show()
            local win = embedded and OldKraken.UIHub.pages.workshop.frame.ordersView or OldKrakenWorkshopOrdersFrame
            assert(win and win.whisper, 'expected whisper button on orders window')
            assert(not win.whisper:IsShown(), 'whisper button must be hidden when no order is selected')
        ''')

        # Bob creates an order and sends it to Alice
        bob.execute('''
            OldKraken.WorkshopOrders:Show(); local f=OldKrakenWorkshopOrdersFrame
            pickOrderRecipe(f.orderForm,'Manual potion',171,0,9001)
            click('Опублікувати')
        ''')
        tick(bob); flush(bob, alice)

        # Dave creates an order and sends it to Alice
        dave.execute('''
            OldKraken.WorkshopOrders:Show(); local f=OldKrakenWorkshopOrdersFrame
            pickOrderRecipe(f.orderForm,'Late potion',171,0,9002)
            click('Опублікувати')
        ''')
        tick(dave); flush(dave, alice)

        # Alice creates her order (initially open, no worker -> whisper hidden)
        alice.execute('''
            if embedded then
                local workshop = OldKraken.UIHub.pages.workshop.frame
                workshop.newOrder.scripts.OnClick(workshop.newOrder)
                pickOrderRecipe(workshop.ordersView.createForm,'Manual potion',171,0,9001)
                click('Опублікувати')
            else
                local f=OldKrakenWorkshopOrdersFrame
                pickOrderRecipe(f.orderForm,'Manual potion',171,0,9001)
                click('Опублікувати')
            end
            local ownOrders = OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderOwners['Alice Mon']
            for k, o in pairs(ownOrders) do
                if o.item == 'Manual potion' then __ownKey = k break end
            end
            assert(__ownKey, 'expected Alice order')
            OldKraken.WorkshopOrders:Show(__ownKey)
            local win = embedded and OldKraken.UIHub.pages.workshop.frame.ordersView or OldKrakenWorkshopOrdersFrame
            assert(not win.whisper:IsShown(), 'whisper button must be hidden for own order without worker')
        ''')
        tick(alice); flush(alice, carol)

        # Carol offers on Alice's order ('Manual potion')
        carol.execute('''
            local s = OldKraken.DB.workshop.guilds['Realm\\001Guild']
            s.recipes['Carol Mon'] = {[9001]={recipe=9001,item=0,profession=171,seen=now,name='Manual potion',product='Manual potion'}}
            local targetKey
            for k, o in pairs(s.orderObserved) do
                if o.owner == 'Alice Mon' and o.item == 'Manual potion' then targetKey = k break end
            end
            assert(targetKey, 'expected Alice order on Carol')
            OldKraken.WorkshopOrders:Show(targetKey)
            click('Запропонувати')
        ''')
        tick(carol); flush(carol, alice); tick(alice); flush(alice, carol)

        # Alice assigns Carol to her order
        alice.execute('''
            OldKraken.WorkshopOrders:Show(__ownKey)
            local win = embedded and OldKraken.UIHub.pages.workshop.frame.ordersView or OldKrakenWorkshopOrdersFrame
            local b = win.candidates[1].choose
            b.scripts.OnClick(b)
        ''')

        alice.execute('''
            local sentTells = {}
            function ChatFrame_SendTell(target) sentTells[#sentTells + 1] = target end
            local rosterState = { ['Bob Mon'] = true, ['Carol Mon'] = false }
            function GetNumGuildMembers() return 2 end
            function GetGuildRosterInfo(i)
                if i == 1 then return 'Bob Mon', nil, nil, nil, 'Warrior', nil, nil, nil, rosterState['Bob Mon'] end
                if i == 2 then return 'Carol Mon', nil, nil, nil, 'Mage', nil, nil, nil, rosterState['Carol Mon'] end
            end

            local win = embedded and OldKraken.UIHub.pages.workshop.frame.ordersView or OldKrakenWorkshopOrdersFrame

            local observed = OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderObserved
            local bobKey, daveKey
            for k, o in pairs(observed) do
                if o.owner == 'Bob Mon' then bobKey = k
                elseif o.owner == 'Dave Mon' then daveKey = k end
            end
            assert(bobKey and daveKey, 'expected Bob and Dave orders in observed')

            -- 1. Non-owner viewing order from online owner (Bob Mon)
            OldKraken.WorkshopOrders:Show(bobKey)
            assert(win.details.text:find('онлайн', 1, true), 'expected online owner status in details')
            assert(win.whisper:IsShown(), 'whisper button must be shown for non-owner order')
            assert(win.whisper.target == 'Bob Mon', 'expected whisper target Bob Mon, got ' .. tostring(win.whisper.target))
            win.whisper.scripts.OnClick(win.whisper)
            assert(sentTells[#sentTells] == 'Bob Mon', 'expected ChatFrame_SendTell(Bob Mon)')

            -- 2. Owner goes offline -> offline status
            rosterState['Bob Mon'] = false
            OldKraken.WorkshopOrders:Show(bobKey)
            assert(win.details.text:find('офлайн', 1, true), 'expected offline owner status in details')

            -- 3. Unknown owner status (Dave Mon not in guild roster)
            OldKraken.WorkshopOrders:Show(daveKey)
            assert(win.details.text:find('невідомо', 1, true), 'expected unknown owner status in details')
            assert(win.whisper:IsShown() and win.whisper.target == 'Dave Mon', 'expected whisper target Dave Mon')

            -- 4. Own order with worker Carol Mon -> online status & whisper target is Carol Mon
            OldKraken.WorkshopOrders:Show(__ownKey)
            assert(win.details.text:find('онлайн', 1, true), 'expected online status for self-owned order')
            assert(win.whisper:IsShown(), 'whisper button must be shown when own order has another worker')
            assert(win.whisper.target == 'Carol Mon', 'expected whisper target Carol Mon, got ' .. tostring(win.whisper.target))
            win.whisper.scripts.OnClick(win.whisper)
            assert(sentTells[#sentTells] == 'Carol Mon', 'expected ChatFrame_SendTell(Carol Mon)')

            -- 6. Safe guard when ChatFrame_SendTell is unavailable
            local prevSendTell = ChatFrame_SendTell
            ChatFrame_SendTell = nil
            win.whisper.scripts.OnClick(win.whisper)
            ChatFrame_SendTell = prevSendTell

            -- 7. Layout bounds check
            local wp = win.whisper.anchorPoints and win.whisper.anchorPoints[1]
            assert(wp, 'expected SetPoint on whisper button')
            if embedded then
                assert(win.detailItemHover and win.detailItemHover.width == 270, 'expected narrowed detailItemHover width 270, got ' .. tostring(win.detailItemHover and win.detailItemHover.width))
                assert(wp[4] == 796 and wp[5] == -192, 'expected embedded whisper button at (796, -192)')
                local lastTitlePoint = win.detailTitle.anchorPoints[#win.detailTitle.anchorPoints]
                assert(lastTitlePoint and lastTitlePoint[1] == 'RIGHT' and lastTitlePoint[4] == -116, 'expected detailTitle RIGHT offset -116')
            else
                assert(wp[4] == 753 and wp[5] == -76, 'expected standalone whisper button at (753, -76)')
            end
        ''')


if __name__ == '__main__':
    test_active_order_visibility()
    test_orders()
    test_relayed_actions_cannot_impersonate_worker()
    test_embedded_orders()
    test_incomplete_profession_scan()
    test_partial_recipe_scan_retains_records()
    test_order_relay_and_owner_authority()
    test_bop_filter_reloads_after_item_data()
    test_open_create_form_preferred_profession_and_back()
    test_create_order_preview_crafters_update_isolation()
    test_owner_online_status_and_whisper()
    print('Workshop order checks passed')
