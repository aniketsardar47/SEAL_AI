from backend.chat_store import (
    delete_chat_for_user,
    list_chats_for_user,
    load_chat_for_user,
    save_chat_for_user,
)


def test_user_scoped_chat_store_api_exists():
    assert callable(save_chat_for_user)
    assert callable(load_chat_for_user)
    assert callable(list_chats_for_user)
    assert callable(delete_chat_for_user)
