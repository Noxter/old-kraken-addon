from test_guild_statics import make_env


def test_acceptance_updates_roster_and_other_clients():
    leader = make_env(player_name='Лидер')
    player = make_env(player_name='Гравець')
    observer = make_env(player_name='Інший')
    leader.execute('''
        local S=OldKraken.GuildStatics
        local s=S:SaveStatic({name='Raid',size=10,style='progress',loot='MS',days={'Пн'},
            timeStart='20:00',timeEnd='23:00',open=true,needs={T=0,H=1,D=8},desc='',
            roster={{name='Лидер',classFile='WARRIOR',role='T'}}})
        assert(s and #s.roster==1); staticId=s.id; staticPayload=S._encodeStatic(s)
    ''')
    payload=leader.globals().staticPayload
    static_id=leader.globals().staticId
    for target in (player,observer):
        target.globals().staticPayload=payload
        target.execute("OldKraken.Communication.handlers.STNEW('Лидер',nil,staticPayload)")
    player.globals().staticId=static_id
    player.execute('''
        local ok=OldKraken.GuildStatics:SubmitApplication(staticId,{applicant='Гравець',classFile='MAGE',level=60,role='D',attendance='full',note=''})
        assert(ok)
        appFrames={}
        for _,q in ipairs(OldKraken.Communication.queue) do if q.job.kind=='STAPP' then appFrames[#appFrames+1]=q.message end end
        assert(#appFrames>0)
    ''')
    for frame in player.globals().appFrames.values():
        leader.globals().frame=frame
        leader.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'WHISPER','Гравець')")
    leader.execute('''
        local S=OldKraken.GuildStatics
        local comm=OldKraken.Communication
        comm.queue={}; comm.pendingTransmissions={}; comm.reservedReplaySlots=0
        local inbox=S:GetInboxForStatic(staticId); assert(#inbox==1)
        assert(S:DecideApplication(inbox[1].id,'accepted'))
        assert(#S:GetStatic(staticId).roster==2)
        updates={}
        for _,q in ipairs(comm.queue) do if q.job.kind=='STUPD' then updates[#updates+1]=q.message end end
        assert(#updates>0)
    ''')
    for target in (player,observer):
        target.globals().staticId=static_id
        for frame in leader.globals().updates.values():
            target.globals().frame=frame
            target.execute("OldKraken.Communication:OnAddonMessage('OLDKRKN',frame,'GUILD','Лидер')")
        target.execute("assert(#OldKraken.GuildStatics:GetStatic(staticId).roster==2,'accepted player not reflected in roster')")


if __name__ == '__main__':
    test_acceptance_updates_roster_and_other_clients()
    print('Statics roster end-to-end check passed')
