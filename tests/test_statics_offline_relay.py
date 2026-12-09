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




def test_owner_recovery_from_peer_relay_and_idempotency():
    owner_pc=make_env('Лидер')
    peer=make_env('Гравець')
    owner_laptop=make_env('Лидер',enable_timers=True)
    owner_pc.execute('''
        local S=OldKraken.GuildStatics
        local s=S:SaveStatic({name='Raid',size=10,style='progress',loot='MS',days={'Пн','Ср'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=5},desc='Main static',
            roster={
                {name='Лидер',classFile='WARRIOR',role='T'},
                {name='Гравець1',classFile='MAGE',role='D'},
                {name='Гравець2',classFile='PRIEST',role='H'},
                {name='Гравець3',classFile='ROGUE',role='D'},
            }})
        staticId=s.id; payload=S._encodeStatic(s)
    ''')
    peer.globals().staticId=owner_pc.globals().staticId
    peer.globals().payload=owner_pc.globals().payload
    owner_laptop.globals().staticId=owner_pc.globals().staticId
    peer.execute('''
        C_Timer={After=function(_,fn) pending=fn end}
        OldKraken.Communication.handlers.STNEW('Лидер',nil,payload)
        assert(not OldKraken.GuildStatics:GetStatic(staticId).relayed)
        OldKraken.Communication.queue={}
    ''')
    owner_laptop.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        assert(S:GetStatic(staticId)==nil)
        assert(S:RequestSync(true))
        stqFrames={}
        for _,q in ipairs(C.queue) do if q.job.kind=='STQ' then stqFrames[#stqFrames+1]=q.message end end
        assert(#stqFrames>0)
        C.queue={}; C.pendingTransmissions={}; C.reservedReplaySlots=0
    ''')
    for frame in owner_laptop.globals().stqFrames.values():
        peer.globals().frame=frame
        peer.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'GUILD','Лидер')")
    peer.execute('''
        assert(pending); pending()
        relayFrames={}
        for _,q in ipairs(OldKraken.Communication.queue) do if q.job.kind=='STRELAY' then relayFrames[#relayFrames+1]=q.message end end
        assert(#relayFrames>0)
    ''')
    for frame in peer.globals().relayFrames.values():
        owner_laptop.globals().frame=frame
        owner_laptop.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'GUILD','Гравець')")
    owner_laptop.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        local s=S:GetStatic(staticId)
        assert(s~=nil,'RL must recover missing static from peer relay')
        assert(not s.relayed,'recovered owner static must not be marked relayed')
        assert(s.rl=='Лидер' and s.name=='Raid' and #s.roster==4)
        assert(#C.queue==0,'applying relay must not trigger a relay loop')
    ''')
    for frame in peer.globals().relayFrames.values():
        owner_laptop.globals().frame=frame
        owner_laptop.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'GUILD','Інший')")
    owner_laptop.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        assert(#S:ListStatics()==1,'repeated relay must not duplicate static')
        assert(#C.queue==0,'repeated relay must not trigger a relay loop')
        local edited,err=S:SaveStatic({id=staticId,name='Raid Updated',size=10,style='progress',loot='MS',
            days={'Пн','Ср'},timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=4},desc='Recovered'})
        assert(edited~=nil and edited.rev==2 and edited.name=='Raid Updated',tostring(err))
        assert(S:RemoveRosterMember(staticId,'Гравець3'))
        assert(#S:GetStatic(staticId).roster==3)
        C.queue={}
        C.handlers.STQ('Гравець',nil,'')
        local sentSync=false
        for _,q in ipairs(C.queue) do if q.job.kind=='STSYNC' then sentSync=true end end
        assert(sentSync,'recovered owner must answer STQ with STSYNC')
    ''')


def test_owner_recovery_guards_against_stale_tombstone_and_invalid_guild():
    owner=make_env('Лидер')
    owner.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        local s=S:SaveStatic({name='Old Name',size=10,style='progress',loot='MS',days={'Пн'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=5},desc='',roster={}})
        staticId=s.id
        stalePayload=S._encodeStatic(s)
        local updated=S:SaveStatic({id=staticId,name='New Name',size=10,style='progress',loot='MS',days={'Пн'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=5},desc='',roster={}})
        assert(updated.rev==2)
        updated.rev=999; higherRevPayload=S._encodeStatic(updated); updated.rev=2
        C.handlers.STRELAY('Гравець',nil,stalePayload)
        assert(S:GetStatic(staticId).name=='New Name' and S:GetStatic(staticId).rev==2,
            'stale peer relay must not overwrite newer local RL state')
        C.handlers.STRELAY('Гравець',nil,higherRevPayload)
        assert(S:GetStatic(staticId).rev==2,
            'peer relay must not overwrite existing local RL state regardless of rev')

        assert(S:DeleteStatic(staticId))
        assert(S:GetStatic(staticId)==nil)
        C.handlers.STRELAY('Гравець',nil,stalePayload)
        assert(S:GetStatic(staticId)==nil,'tombstone must prevent resurrecting deleted static from peer relay')
    ''')

    fresh_rl=make_env('Лидер')
    fresh_rl.globals().stalePayload=owner.globals().stalePayload
    fresh_rl.globals().staticId=owner.globals().staticId
    fresh_rl.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        C.handlers.STRELAY('Гравець',nil,'invalid\001payload')
        assert(S:GetStatic(staticId)==nil,'invalid payload must be rejected')
        C.handlers.STRELAY('Лидер',nil,stalePayload)
        assert(S:GetStatic(staticId)==nil,'STRELAY with sender==rl must be rejected')
        local origGuild=GetGuildInfo
        GetGuildInfo=function() return nil end
        C.handlers.STRELAY('Гравець',nil,stalePayload)
        GetGuildInfo=origGuild
        assert(S:GetStatic(staticId)==nil,'record without guild must be rejected')
        GetGuildInfo=function() return 'Other Guild' end
        C.handlers.STRELAY('Гравець',nil,stalePayload)
        GetGuildInfo=origGuild
        assert(S:GetStatic(staticId)==nil,'record received in another guild must not appear in target guild')
    ''')




if __name__=='__main__':
    test_cached_static_relay_and_owner_authority()
    test_relay_respects_tombstones_and_busy_transport()
    test_owner_delete_overrides_spoofed_relay_and_blocks_second_hop()
    test_owner_recovery_from_peer_relay_and_idempotency()
    test_owner_recovery_guards_against_stale_tombstone_and_invalid_guild()
    print('Offline static relay checks passed')
