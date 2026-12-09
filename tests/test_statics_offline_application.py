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


if __name__=='__main__':
    test_offline_queue_survives_reload_and_sends_privately()
    test_online_status_uses_actual_roster()
    print('Offline application queue checks passed')
