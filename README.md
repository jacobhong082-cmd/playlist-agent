# playlist-agent

**playlist-agent** is a personal automation tool for the **Yunseul Coffee** YouTube channel (formerly Calm Coffee Playlist). It prepares the owner's own instrumental night-jazz playlist videos and, after the owner approves each one, uploads it to the owner's own channel.

**This tool uses YouTube API Services.** By using it you agree to the [YouTube Terms of Service](https://www.youtube.com/t/terms).

- 🔒 [Privacy Policy](PRIVACY.md)
- 📄 [Terms of Service](TERMS.md)
- [Google Privacy Policy](https://policies.google.com/privacy)

## How it works

1. The agent builds a playlist video from AI-composed instrumental music and licensed stock footage.
2. It sends a preview to the owner's Telegram with ✅ / ❌ buttons.
3. Only after the owner taps ✅, it uploads the video with the YouTube Data API (`videos.insert`, `thumbnails.set`) and marks it as altered or synthetic content and not made for kids.

The tool works only on the owner's own channel. It has no other users.
