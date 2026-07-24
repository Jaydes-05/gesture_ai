from action_dispatcher import dispatch, set_context

set_context("media_player")

dispatch("thumbs_up")   # should increase volume