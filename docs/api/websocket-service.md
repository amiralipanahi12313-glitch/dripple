# WebSocket Service API

Connect to: ws://api.dripple.com/ws/{user_id}

Authentication: Pass JWT token as query parameter:

ws://api.dripple.com/ws/123?token=eyJhbGciOi...

## Client to Server Events

### Send Message

{
    "type": "message",
    "receiver_id": 2,
    "text": "Hello, how are you?",
    "message_id": "msg_abc123",
    "media_url": "",
    "is_voice": false
}

### Typing Start

{
    "type": "typing_start",
    "receiver_id": 2
}

### Typing Stop

{
    "type": "typing_stop",
    "receiver_id": 2
}

### Read Receipt

{
    "type": "message_read",
    "message_id": "msg_abc123",
    "sender_id": 2
}

### Delete Message (for everyone)

{
    "type": "message_delete",
    "message_id": "msg_abc123"
}

### Check Online Status

{
    "type": "presence_check",
    "user_ids": [2, 3, 4]
}

### Subscribe to Room

{
    "type": "subscribe",
    "room": "group_abc"
}

### Ping (keepalive)

{
    "type": "ping"
}

## Server to Client Events

### New Message

{
    "type": "new_message",
    "message_id": "msg_abc123",
    "sender_id": 2,
    "text": "Hello!",
    "media_url": "",
    "timestamp": 1718300000
}

### Message Sent Confirmation

{
    "type": "message_sent",
    "message_id": "msg_abc123",
    "status": "delivered"
}

### Message Read

{
    "type": "message_read",
    "message_id": "msg_abc123",
    "read_by": 2,
    "timestamp": 1718300001
}

### Message Deleted

{
    "type": "message_deleted",
    "message_id": "msg_abc123",
    "deleted_by": 1,
    "timestamp": 1718300002
}

### User Online

{
    "type": "user_online",
    "user_id": 2
}

### User Offline

{
    "type": "user_offline",
    "user_id": 2
}

### Typing Indicator

{
    "type": "typing_start",
    "user_id": 2
}

### Presence Status

{
    "type": "presence_status",
    "statuses": {
        "2": true,
        "3": false,
        "4": true
    }
}

### Notification

{
    "type": "notification",
    "notification": {
        "type": "like",
        "actor_id": 3,
        "post_id": 42,
        "message": "John liked your post"
    }
}

### Pong (keepalive response)

{
    "type": "pong",
    "timestamp": 1718300003
}

### Error

{
    "type": "error",
    "message": "Failed to process event",
    "original_type": "message"
}
