from pyrogram import Client


def main():
    api_id = int(input("Enter API_ID: ").strip())
    api_hash = input("Enter API_HASH: ").strip()

    with Client("vc_assistant_gen", api_id=api_id, api_hash=api_hash, in_memory=True) as app:
        session_string = app.export_session_string()
        print("\n✅ STRING_SESSION (രഹസ്യമായി സൂക്ഷിക്കുക):\n")
        print(session_string)


if __name__ == "__main__":
    main()
  
