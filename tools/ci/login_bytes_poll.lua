-- Appended ONLY to the assembled social module on the disposable runner.
-- Start at poll, bypassing provider discovery, browser and network. Leave
-- the real response handler, finish(), fields and login timer untouched.
function ChaosSocialLogin.testPoll(account, password)
  local req = { expiresIn = 60, interval = 2 }
  local box = displayCancelBox('Test', 'Test')
  current = { req = req, box = box, startedAt = os.time() }
  post = function(_, body, callback)
    assert(body.action == 'poll')
    scheduleEvent(function()
      callback({ ok = true, account = account, password = password, expiresIn = 60 })
    end, 1)
  end
  current.event = scheduleEvent(poll, 1)
end
