from test_guild_statics import make_env


def test_cached_static_relay_and_owner_authority():
    owner=make_env('Лидер')
    peer=make_env('Гравець')
    viewer=make_env('Інший')
    owner.execute('''
        local S=OldKraken.GuildStatics
        local s=S:SaveStatic({name='Raid',size=10,style='progress',loot='MS',days={'Пн'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=5},desc='',
            roster={{name='Лидер',classFile='WARRIOR',role='T'}}})
        staticId=s.id; payload=S._encodeStatic(s)
        s.rev=999; spoofedPayload=S._encodeStatic(s); s.rev=1
    ''')
    for client in (peer,viewer):
        client.globals().staticId=owner.globals().staticId
        client.globals().payload=owner.globals().payload
    peer.execute('''
        C_Timer={After=function(delay,fn) pending=fn end}
        OldKraken.Communication.handlers.STNEW('Лидер',nil,payload)
        assert(not OldKraken.GuildStatics:GetStatic(staticId).relayed)
        OldKraken.Communication.queue={}
        OldKraken.Communication.handlers.STQ('Інший',nil,'')
        assert(pending); pending()
        relayFrames={}
        for _,q in ipairs(OldKraken.Communication.queue) do if q.job.kind=='STRELAY' then relayFrames[#relayFrames+1]=q.message end end
        assert(#relayFrames>0)
    ''')
    for frame in peer.globals().relayFrames.values():
        viewer.globals().frame=frame
        viewer.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'GUILD','Гравець')")
    viewer.execute("local s=OldKraken.GuildStatics:GetStatic(staticId); assert(s and s.relayed and #s.roster==1)")
    viewer.globals().spoofedPayload=owner.globals().spoofedPayload
    viewer.execute('''
        OldKraken.Communication.handlers.STRELAY('Гравець',nil,spoofedPayload)
        assert(OldKraken.GuildStatics:GetStatic(staticId).rev==999)
        OldKraken.Communication.handlers.STSYNC('Лидер',nil,payload)
        local s=OldKraken.GuildStatics:GetStatic(staticId)
        assert(s.rev==1 and not s.relayed,'authenticated owner must override an unverified copy')
        OldKraken.Communication.handlers.STRELAY('Гравець',nil,spoofedPayload)
        assert(OldKraken.GuildStatics:GetStatic(staticId).rev==1,'relays cannot overwrite owner data')
    ''')


def test_relay_respects_tombstones_and_busy_transport():
    owner=make_env('Лидер')
    peer=make_env('Гравець')
    viewer=make_env('Інший')
    owner.execute('''
        local S=OldKraken.GuildStatics
        local s=S:SaveStatic({name='Raid',size=10,style='progress',loot='MS',days={'Пн'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=5},desc='',roster={}})
        staticId=s.id; payload=S._encodeStatic(s)
    ''')
    for client in (peer,viewer):
        client.globals().staticId=owner.globals().staticId
        client.globals().payload=owner.globals().payload
    peer.execute('''
        local C=OldKraken.Communication
        C.handlers.STNEW('Лидер',nil,payload)
        scheduled={}; C_Timer={After=function(_,fn) scheduled[#scheduled+1]=fn end}
        C.queue={}
        C.handlers.STQ('Інший',nil,'')
        assert(#scheduled==1)
        C.queue={1,2,3,4,5,6,7,8,9}; scheduled[1]()
        assert(#scheduled==2,'busy transport must retry the relay')
        C.queue={}; scheduled[2]()
        assert(#C.queue>0 and C.queue[1].job.kind=='STRELAY')
    ''')
    viewer.execute('''
        local C=OldKraken.Communication
        C.handlers.STSYNC('Лидер',nil,payload)
        C.handlers.STDEL('Лидер',nil,OldKraken.GroupFinder._pack({staticId,'Лидер','2','1700000000'}))
        assert(not OldKraken.GuildStatics:GetStatic(staticId))
        C.handlers.STRELAY('Гравець',nil,payload)
        assert(not OldKraken.GuildStatics:GetStatic(staticId),'stale relay must not resurrect deleted static')
    ''')



def test_owner_delete_overrides_spoofed_relay_and_blocks_second_hop():
    owner=make_env('Лідер')
    viewer=make_env('Інший')
    owner.execute('''
        local S=OldKraken.GuildStatics
        local s=S:SaveStatic({name='Raid',size=10,style='progress',loot='MS',days={'Пн'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=5},desc='',roster={}})
        staticId=s.id
        s.rev=999; spoofedPayload=S._encodeStatic(s); s.rev=1
    ''')
    viewer.globals().staticId=owner.globals().staticId
    viewer.globals().spoofedPayload=owner.globals().spoofedPayload
    viewer.execute('''
        local C=OldKraken.Communication
        local scheduled=0
        C_Timer={After=function() scheduled=scheduled+1 end}
        C.handlers.STRELAY('Гравець',nil,spoofedPayload)
        local s=OldKraken.GuildStatics:GetStatic(staticId)
        assert(s and s.relayed and s.rev==999)
        C.handlers.STQ('Інший2',nil,'')
        assert(scheduled==0,'relayed copy must not be re-relayed')
        C.handlers.STDEL('Лідер',nil,OldKraken.GroupFinder._pack({staticId,'Лідер','2','1700000000'}))
        assert(not OldKraken.GuildStatics:GetStatic(staticId),'owner delete must override spoofed relay rev')
    ''')




if __name__=='__main__':
    test_cached_static_relay_and_owner_authority()
    test_relay_respects_tombstones_and_busy_transport()
    test_owner_delete_overrides_spoofed_relay_and_blocks_second_hop()
    print('Offline static relay checks passed')
