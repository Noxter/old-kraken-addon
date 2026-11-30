from pathlib import Path

from lupa.lua51 import LuaRuntime


def test_secret_system_message_is_ignored_before_string_operations():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
    OldKraken = {}
    function GetTime() return 100 end
    function GetServerTime() return 1234567890 end
    function CreateFrame()
        return { RegisterEvent = function() end, SetScript = function() end }
    end
    function UnitName() return 'Tester' end
    function IsInGuild() return true end
    function GetGuildInfo() return 'Guild' end
    function issecretvalue(value) return value == 'SECRET_SYSTEM_MESSAGE' end
    ''')
    lua.execute(
        (Path(__file__).resolve().parents[1] / 'Communication.lua').read_text(encoding='utf-8')
    )
    lua.execute('''
    -- If the secret guard is missing or runs too late, extraction reaches :match().
    string.match = function() error('secret message reached string matching') end
    assert(OldKraken.Communication:OnSystemMessage('SECRET_SYSTEM_MESSAGE') == false)
    ''')


if __name__ == '__main__':
    test_secret_system_message_is_ignored_before_string_operations()
    print('Secret system message checks passed')
