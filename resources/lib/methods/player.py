# -*- coding: utf-8 -*-
# License: GPL v.3 https://www.gnu.org/copyleft/gpl.html
import time
import xbmc
from jurialmunkey.ftools import cached_property
from jurialmunkey.jsnrpc import get_jsonrpc
from jurialmunkey.parser import try_int


class PlayerStreamSetter:
    method = None
    stream_key = None

    def __init__(self, index, reload_property='UID'):
        self.index = index
        self.reload_property = reload_property

    @cached_property
    def params(self):
        return self.get_params()

    def get_params(self):
        return {'playerid': 1, self.stream_key: try_int(self.index)}

    def run(self):
        get_jsonrpc(self.method, self.params)
        xbmc.executebuiltin(f'SetProperty({self.reload_property},{time.time()})')


class AudioStreamSetter(PlayerStreamSetter):
    method = 'Player.SetAudioStream'
    stream_key = 'stream'


class SubtitleSetter(PlayerStreamSetter):
    method = 'Player.SetSubtitle'
    stream_key = 'subtitle'

    def get_params(self):
        return dict(super().get_params(), enable=True)


class ViewModeSetter(PlayerStreamSetter):
    """The index is Kodi's name for the view mode, for example stretch16x9"""
    method = 'Player.SetViewMode'

    def get_params(self):
        return {'viewmode': self.index}


class MusicTrackPlayer:
    """Plays a position in the music playlist without leaving the current window, unlike PlayMedia"""
    playlistid = 0

    def __init__(self, position):
        self.position = position

    @cached_property
    def item(self):
        return self.get_item()

    def get_item(self):
        return {'playlistid': self.playlistid, 'position': try_int(self.position) - 1}

    def run(self):
        get_jsonrpc('Player.Open', {'item': self.item})


class MusicAlbumPlayer(MusicTrackPlayer):
    """Replaces the music playlist with an album first. Kodi shuffles the album as it is added when shuffle is on"""

    def __init__(self, position, albumid):
        super().__init__(position)
        self.albumid = albumid

    def load(self):
        get_jsonrpc('Playlist.Clear', {'playlistid': self.playlistid})
        get_jsonrpc('Playlist.Add', {'playlistid': self.playlistid, 'item': {'albumid': try_int(self.albumid)}})

    def run(self):
        self.load()
        super().run()


class MusicAlbumTrackPlayer(MusicAlbumPlayer):
    """Plays a position in the album of a song. Turns shuffle off until the track starts so that the position matches"""

    def __init__(self, position, songid):
        super().__init__(position, self.get_albumid(songid))

    @staticmethod
    def get_albumid(songid):
        params = {'songid': try_int(songid), 'properties': ['albumid']}
        return get_jsonrpc('AudioLibrary.GetSongDetails', params)['result']['songdetails']['albumid']

    @property
    def is_shuffled(self):
        return xbmc.getCondVisibility('Playlist.IsRandom')

    def run(self):
        if not self.is_shuffled:
            return super().run()
        xbmc.executebuiltin('PlayerControl(RandomOff)', True)
        super().run()
        xbmc.executebuiltin('PlayerControl(RandomOn)', True)


def set_player_subtitle(set_player_subtitle, reload_property='UID', **kwargs):
    SubtitleSetter(set_player_subtitle, reload_property).run()


def set_player_audiostream(set_player_audiostream, reload_property='UID', **kwargs):
    AudioStreamSetter(set_player_audiostream, reload_property).run()


def set_player_viewmode(set_player_viewmode, reload_property='UID', **kwargs):
    ViewModeSetter(set_player_viewmode, reload_property).run()


def set_player_musictrack(set_player_musictrack, albumid=None, songid=None, **kwargs):
    """
    Plays a position, counted from one, in the music playlist
    Use albumid to play an album instead, or songid to play a position in the album which has that song
    """
    if songid:
        return MusicAlbumTrackPlayer(set_player_musictrack, songid).run()
    if albumid:
        return MusicAlbumPlayer(set_player_musictrack, albumid).run()
    return MusicTrackPlayer(set_player_musictrack).run()
