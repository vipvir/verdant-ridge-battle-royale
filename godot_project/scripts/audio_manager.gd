extends Node
## Global Sound & Music Engine for Dhaka Last Survivor BR.
## Uses a polyphonic AudioStreamPlayer pool for zero-dropout gunfire, hitmarkers,
## explosions, footsteps, UI clicks, and a seamless Lobby tactical theme loop.

const SFX_PATHS := {
	"fire_ar":       "res://assets/audio/fire_ar.wav",
	"fire_smg":      "res://assets/audio/fire_smg.wav",
	"fire_shotgun":  "res://assets/audio/fire_shotgun.wav",
	"fire_sniper":   "res://assets/audio/fire_sniper.wav",
	"fire_pistol":   "res://assets/audio/fire_pistol.wav",
	"fire_launcher": "res://assets/audio/fire_launcher.wav",
	"reload":        "res://assets/audio/reload.wav",
	"katana_swing":  "res://assets/audio/katana_swing.wav",
	"hit_marker":    "res://assets/audio/hit_marker.wav",
	"headshot":      "res://assets/audio/headshot.wav",
	"explosion":     "res://assets/audio/explosion.wav",
	"heal":          "res://assets/audio/heal.wav",
	"gloo_wall":     "res://assets/audio/gloo_wall.wav",
	"footstep":      "res://assets/audio/footstep.wav",
	"ui_click":      "res://assets/audio/ui_click.wav",
	"lobby_theme":   "res://assets/audio/lobby_theme.wav",
}

var _streams: Dictionary = {}
var _pool: Array[AudioStreamPlayer] = []
var _pool_idx: int = 0
var _bgm: AudioStreamPlayer
var muted: bool = false


func _ready() -> void:
	for k in SFX_PATHS:
		var st := load(SFX_PATHS[k])
		if st:
			if k == "lobby_theme" and st is AudioStreamWAV:
				st.loop_mode = AudioStreamWAV.LOOP_FORWARD
				st.loop_end = int(st.mix_rate * 8.0)
			_streams[k] = st

	for i in range(10):
		var p := AudioStreamPlayer.new()
		p.bus = "Master"
		add_child(p)
		_pool.append(p)

	_bgm = AudioStreamPlayer.new()
	_bgm.bus = "Master"
	_bgm.volume_db = -10.5
	add_child(_bgm)


func play_sfx(key: String, vol_db: float = -2.0, pitch_jitter: float = 0.04) -> void:
	if muted or not (key in _streams):
		return
	var p: AudioStreamPlayer = _pool[_pool_idx]
	_pool_idx = (_pool_idx + 1) % _pool.size()
	p.stream = _streams[key]
	p.volume_db = vol_db
	p.pitch_scale = randf_range(1.0 - pitch_jitter, 1.0 + pitch_jitter) if pitch_jitter > 0.0 else 1.0
	p.play()


func play_lobby_bgm() -> void:
	if muted or not ("lobby_theme" in _streams):
		return
	if _bgm.stream != _streams["lobby_theme"]:
		_bgm.stream = _streams["lobby_theme"]
	if not _bgm.playing:
		_bgm.play()


func stop_lobby_bgm() -> void:
	if _bgm and _bgm.playing:
		_bgm.stop()


func set_muted(val: bool) -> void:
	muted = val
	if muted:
		stop_lobby_bgm()
	else:
		play_lobby_bgm()
