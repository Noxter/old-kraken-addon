from pathlib import Path
from test_guild_statics import make_env


def test_offline_queue_survives_reload_and_sends_privately():
    owner=make_env('Лидер',enable_timers=True)
    player=make_env('Гравець',enable_timers=True)
    owner.execute('''
        local S=OldKraken.GuildStatics
        local s=S:SaveStatic({name='Raid',size=10,style='progress',loot='MS',days={'Пн'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=5},desc='',roster={}})
        staticId=s.id; payload=S._encodeStatic(s)
    ''')
    player.globals().payload=owner.globals().payload
    player.globals().staticId=owner.globals().staticId
    player.execute('''
        local C=OldKraken.Communication
        C.handlers.STNEW('Лидер',nil,payload)
        OldKraken.Roster.members={{name='Лидер',online=false}}
        C.queue={}; C.pendingTransmissions={}; C.reservedReplaySlots=0
        local ok=OldKraken.GuildStatics:SubmitApplication(staticId,{applicant='Гравець',classFile='MAGE',level=60,role='D',attendance='full',note='private'})
        assert(ok and #C.queue==0)
        assert(OldKraken.GuildStatics:GetMyAppFor(staticId,'Гравець').delivery=='waiting')
        C.handlers={}; OldKraken._events={}
    ''')
    source=(Path(__file__).resolve().parents[1]/'GuildStatics.lua').read_text(encoding='utf-8')
    player.execute(source)
    player.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        assert(S:GetMyAppFor(staticId,'Гравець').delivery=='waiting')
        OldKraken.Roster.members={{name='Лидер',online=true}}
        AdvanceTime(61); applicationTimer()
        local app=S:GetMyAppFor(staticId,'Гравець'); assert(app.delivery=='sent')
        frames={}
        for _,q in ipairs(C.queue) do if q.job.kind=='STAPP' then
            assert(q.channel=='WHISPER' and q.target=='Лидер'); frames[#frames+1]=q.message
        end end
        assert(#frames>0)
    ''')
    for frame in player.globals().frames.values():
        owner.globals().frame=frame
        owner.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'WHISPER','Гравець')")
    owner.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        local inbox=S:GetInboxForStatic(staticId); assert(#inbox==1)
        local a=inbox[1]
        local payload=OldKraken.GroupFinder._pack({a.id,a.staticId,a.applicant,a.classFile,a.level,a.role,a.attendance,a.note,a.createdAt})
        C.handlers.STAPP('Гравець',nil,payload)
        assert(#S:GetInboxForStatic(staticId)==1,'retry must not duplicate the inbox')
        assert(S:DecideApplication(a.id,'rejected'))
        C.queue={}; C.pendingTransmissions={}; C.reservedReplaySlots=0
        C.handlers.STAPP('Гравець',nil,payload)
        assert(#S:GetInboxForStatic(staticId)==0,'retry must not revive a decided application')
        local responded=false
        for _,q in ipairs(C.queue) do if q.job.kind=='STRESP' then responded=true end end
        assert(responded,'retry must receive the previous decision')
    ''')


def test_online_status_uses_actual_roster():
    lua=make_env('Гравець')
    lua.execute('''
        local S=OldKraken.GuildStatics
        OldKraken.Roster=nil
        local online=true
        function GetNumGuildMembers() return 1 end
        function GetGuildRosterInfo() return 'Лидер-Forever',nil,nil,nil,nil,nil,nil,nil,online end
        assert(S:IsPlayerOnline('Лидер Forever'))
        online=false
        assert(not S:IsPlayerOnline('Лидер Forever'),'cached addon presence must not override confirmed offline')
        online=true
        function GetNumGuildMembers() return 2 end
        function GetGuildRosterInfo(i) return i==1 and 'Лидер-Forever' or 'Лидер-Elsewhere',nil,nil,nil,nil,nil,nil,nil,true end
        assert(not S:IsPlayerOnline('Лидер'),'ambiguous short name must not be treated as online')
    ''')



def test_relayed_static_application_waits_for_direct_sync_and_delivers():
    owner=make_env('Лідер',enable_timers=True)
    peer=make_env('Помічник',enable_timers=True)
    viewer=make_env('Гравець',enable_timers=True)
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
        local pending
        C_Timer.After=function(_,fn) pending=fn end
        C.handlers.STNEW('Лідер',nil,payload)
        C.queue={}
        C.handlers.STQ('Гравець',nil,'')
        assert(pending); pending()
        relayFrames={}
        for _,q in ipairs(C.queue) do if q.job.kind=='STRELAY' then relayFrames[#relayFrames+1]=q.message end end
        assert(#relayFrames>0)
    ''')
    for frame in peer.globals().relayFrames.values():
        viewer.globals().frame=frame
        viewer.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'GUILD','Помічник')")
    viewer.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        assert(S:GetStatic(staticId).relayed)
        OldKraken.Roster.members={{name='Лідер',online=false}}
        C.queue={}; C.pendingTransmissions={}; C.reservedReplaySlots=0
        local ok=S:SubmitApplication(staticId,{applicant='Гравець',classFile='MAGE',level=60,role='D',attendance='full',note='from-relay'})
        assert(ok and #C.queue==0)
        assert(S:GetMyAppFor(staticId,'Гравець').delivery=='waiting')
        C.handlers={}; OldKraken._events={}
    ''')
    source=(Path(__file__).resolve().parents[1]/'GuildStatics.lua').read_text(encoding='utf-8')
    viewer.execute(source)
    viewer.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        OldKraken.Roster.members={{name='Лідер',online=true}}
        AdvanceTime(31)
        applicationTimer()
        stqFrames={}
        for _,q in ipairs(C.queue) do if q.job.kind=='STQ' then stqFrames[#stqFrames+1]=q.message end end
        assert(#stqFrames>0,'pending application must request direct sync')
        C.queue={}; C.pendingTransmissions={}; C.reservedReplaySlots=0
    ''')
    owner.execute("OldKraken.Communication.queue={}; OldKraken.Communication.pendingTransmissions={}; OldKraken.Communication.reservedReplaySlots=0")
    for frame in viewer.globals().stqFrames.values():
        owner.globals().frame=frame
        owner.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'GUILD','Гравець')")
    owner.execute('''
        syncFrames={}
        for _,q in ipairs(OldKraken.Communication.queue) do if q.job.kind=='STSYNC' then syncFrames[#syncFrames+1]=q.message end end
        assert(#syncFrames>0)
    ''')
    for frame in owner.globals().syncFrames.values():
        viewer.globals().frame=frame
        viewer.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'GUILD','Лідер')")
    viewer.execute('''
        local S=OldKraken.GuildStatics; local C=OldKraken.Communication
        assert(not S:GetStatic(staticId).relayed,'direct sync must clear relayed flag')
        AdvanceTime(61); applicationTimer()
        assert(S:GetMyAppFor(staticId,'Гравець').delivery=='sent')
        appFrames={}
        for _,q in ipairs(C.queue) do if q.job.kind=='STAPP' then
            assert(q.channel=='WHISPER' and q.target=='Лідер'); appFrames[#appFrames+1]=q.message
        end end
        assert(#appFrames>0)
    ''')
    for frame in viewer.globals().appFrames.values():
        owner.globals().frame=frame
        owner.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'WHISPER','Гравець')")
    owner.execute("assert(#OldKraken.GuildStatics:GetInboxForStatic(staticId)==1)")




def test_stresp_requires_sender_at_static_protocol_floor():
    owner = make_env('Лідер')
    player = make_env('Гравець')
    owner.execute("OldKraken.version = '0.5.14'")
    player.execute("OldKraken.version = '0.5.15'")
    owner.execute('''
        local S = OldKraken.GuildStatics
        local s = S:SaveStatic({name='Raid',size=10,style='progress',loot='MS',days={'Пн'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=1,H=1,D=5},desc='',roster={}})
        assert(s ~= nil)
        staticId = s.id
        staticPayload = S._encodeStatic(s)
    ''')
    player.globals().staticId = owner.globals().staticId
    player.globals().staticPayload = owner.globals().staticPayload
    player.execute('''
        local S, C = OldKraken.GuildStatics, OldKraken.Communication
        C.handlers.STNEW('Лідер', nil, staticPayload)
        C.rosterVersions['Лідер-Forever'] = '0.5.14'
        local ok, appId = S:SubmitApplication(staticId, {applicant='Гравець',classFile='MAGE',level=60,
            role='D',attendance='full',note='protocol floor'})
        assert(ok and appId)
        local app = S:GetMyAppFor(staticId, 'Гравець')
        assert(app and app.status == 'pending' and app.delivery == 'sent')
        local response = OldKraken.GroupFinder._pack({app.id, staticId, app.applicant, 'accepted', '1700000001'})
        local rejectedOk = S:SubmitApplication(staticId, {applicant='Другий',classFile='MAGE',level=60,
            role='D',attendance='full',note='rejected response'})
        assert(rejectedOk)
        local rejectedApp = S:GetMyAppFor(staticId, 'Другий')
        local rejectedResponse = OldKraken.GroupFinder._pack({rejectedApp.id, staticId, rejectedApp.applicant,
            'rejected', '1700000001'})
        S.PROTOCOL_ENFORCEMENT_ENABLED = true
        S.MIN_PROTOCOL_VERSION = '0.5.15'

        -- A non-RL sender must be rejected before the ingress guard can enqueue a presence lookup.
        -- Unknown versions are relevant only after the static's RL identity has been established.
        C.rosterVersions['Сторонній-Forever'] = nil
        C.pendingUnknownSyncSenders = {}
        C.handlers.STRESP('Сторонній', nil, response)
        assert(next(C.pendingUnknownSyncSenders) == nil,
            'non-RL STRESP sender must not enter pendingUnknownSyncSenders')
        assert(app.status == 'pending' and app.delivery == 'sent')

        -- Unknown sender version fails closed for acceptance and leaves the application pending.
        C.rosterVersions['Лідер-Forever'] = nil
        C.handlers.STRESP('Лідер', nil, response)
        assert(app.status == 'pending' and app.delivery == 'sent')

        -- A known 0.5.14 RL is below the floor: its acceptance cannot claim roster membership.
        C.rosterVersions['Лідер-Forever'] = '0.5.14'
        C.handlers.STRESP('Лідер', nil, response)
        assert(app.status == 'pending' and app.delivery == 'sent')

        -- A rejection does not mutate the static roster and remains safe to accept from 0.5.14.
        C.handlers.STRESP('Лідер', nil, rejectedResponse)
        assert(rejectedApp.status == 'rejected' and rejectedApp.delivery == 'delivered')

        -- Once the same RL reports the supported version, its acceptance is accepted.
        C.rosterVersions['Лідер-Forever'] = '0.5.15'
        C.handlers.STRESP('Лідер', nil, response)
        assert(app.status == 'accepted' and app.delivery == 'delivered')
    ''')

if __name__=='__main__':
    test_offline_queue_survives_reload_and_sends_privately()
    test_online_status_uses_actual_roster()
    test_relayed_static_application_waits_for_direct_sync_and_delivers()
    test_stresp_requires_sender_at_static_protocol_floor()
    print('Offline application queue checks passed')
