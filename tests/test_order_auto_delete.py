from test_workshop_orders import client, tick, flush, restart
from pathlib import Path
from lupa.lua51 import LuaRuntime


def test_deletion_and_stale_snapshots():
    alice, bob, carol = (client(name) for name in ('Alice', 'Bob', 'Carol'))
    tick(alice); tick(bob); tick(carol)
    alice.execute('''
        OldKraken.WorkshopOrders:Show()
        pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm,'Manual potion',171,0,9001)
        click('Опублікувати')
        local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
        for k,v in pairs(s.orderOwners['Alice Mon']) do orderKey=k; order=v end
    ''')
    tick(alice)
    alice.execute("for _,p in ipairs(outgoing) do if p[1]=='WORDER' then oldPacket=p[2] end end; assert(oldPacket)")
    old = alice.globals().oldPacket
    flush(alice, bob)
    bob.globals().orderKey = alice.globals().orderKey
    bob.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(s.orderObserved[orderKey]); notices={}")
    alice.execute("order.status='cancelled'; notices={}")
    tick(alice)
    alice.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(not s.orderOwners['Alice Mon'][orderKey] and s.orderDeletes[orderKey]); for _,p in ipairs(outgoing) do if p[1]=='WODEL' then deletion=p[2] end end; assert(deletion)")
    deletion = alice.globals().deletion
    bob.globals().handlers['WODEL']('Impostor Mon', 'GUILD', deletion)
    bob.execute("assert(OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderObserved[orderKey])")
    flush(alice, bob)
    bob.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(not s.orderObserved[orderKey] and not s.orderRelays[orderKey] and s.orderDeletes[orderKey]); for _,n in ipairs(notices) do assert(n[1]~='WORKSHOP_ORDER_NOTICE') end")
    bob.globals().handlers['WORDER']('Alice Mon', 'GUILD', old)
    bob.globals().handlers['WORELAY']('Carol Mon', 'GUILD', old)
    bob.execute("assert(not OldKraken.DB.workshop.guilds['Realm\\001Guild'].orderObserved[orderKey])")
    restart(alice); restart(bob)
    bob.globals().handlers['WORDER']('Alice Mon', 'GUILD', old)
    bob.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(not s.orderObserved[orderKey] and s.orderDeletes[orderKey])")
    tick(alice); flush(alice, carol)
    carol.globals().handlers['WORDER']('Alice Mon','GUILD',old)
    carol.globals().orderKey = alice.globals().orderKey
    carol.execute("local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']; assert(s.orderDeletes[orderKey] and not s.orderObserved[orderKey])")


def test_expiry_completion_and_pending_delivery():
    for state in ('open', 'assigned', 'done', 'cancelled', 'delivered'):
        lua = client('Alice')
        tick(lua)
        lua.globals().state = state
        lua.execute('''
            OldKraken.WorkshopOrders:Show()
            pickOrderRecipe(OldKrakenWorkshopOrdersFrame.orderForm,'Manual potion',171,0,9001)
            click('Опублікувати')
            local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
            for k,v in pairs(s.orderOwners['Alice Mon']) do orderKey=k; order=v end
            order.status=state; order.deadline=now-1
            if state=='assigned' or state=='delivered' or state=='done' then order.worker='Bob Mon' end
        ''')
        tick(lua)
        lua.execute('''
            local s=OldKraken.DB.workshop.guilds['Realm\\001Guild']
            if state=='delivered' then assert(s.orderOwners['Alice Mon'][orderKey] and not s.orderDeletes[orderKey])
            else
                assert(not s.orderOwners['Alice Mon'][orderKey] and s.orderDeletes[orderKey])
                local mark=s.orderDeletes[orderKey]
                assert(mark.item==nil and mark.note==nil and mark.candidates==nil)
            end
        ''')


def test_deletion_protocol_transport():
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
        OldKraken={}; function GetTime() return 100 end
        function GetServerTime() return 1700000000 end
        function GetGuildInfo() return 'Guild' end
        function IsInGuild() return true end
        function UnitName() return 'Alice' end
        function CreateFrame() return {RegisterEvent=function() end,SetScript=function() end} end
    ''')
    lua.execute((Path(__file__).resolve().parents[1]/'Communication.lua').read_text(encoding='utf-8'))
    lua.execute('''
        local c=OldKraken.Communication
        c.ready=true
        local got
        assert(c:RegisterHandler('WODEL',function(sender,id,payload) got=payload end))
        assert(c:SendProtocol('WODEL','deletion marker'))
        c:OnAddonMessage(c.PREFIX,c.queue[1].message,'GUILD','Alice Mon')
        assert(got=='deletion marker')
    ''')


if __name__ == '__main__':
    test_deletion_and_stale_snapshots()
    test_expiry_completion_and_pending_delivery()
    test_deletion_protocol_transport()
    print('Automatic deletion checks passed')
