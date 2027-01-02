# Copyright (C) 2011 by Coolman & Swiss-MAD
#
# In case of reuse of this source code please do not remove this copyright.
#
#	This program is free software: you can redistribute it and/or modify
#	it under the terms of the GNU General Public License as published by
#	the Free Software Foundation, either version 3 of the License, or
#	(at your option) any later version.
#
#	This program is distributed in the hope that it will be useful,
#	but WITHOUT ANY WARRANTY; without even the implied warranty of
#	MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#	GNU General Public License for more details.
#
#	For more information on the GNU General Public License see:
#	<http://www.gnu.org/licenses/>.
#

from . import _
from Components.config import config, configfile, getConfigListEntry
from Components.Button import Button
from .configlistext import ConfigListScreenExt
from Components.ActionMap import ActionMap
from Components.Sources.StaticText import StaticText
from Screens.Screen import Screen
from Screens.LocationBox import LocationBox
from Screens.MessageBox import MessageBox
from enigma import eTimer, getDesktop
import os

from itertools import cycle

try:
	from Plugins.Extensions.CutlistDownloader.plugin import bestCutlist
except ImportError as ie:
	hasCutlistDownloader = False
else:
	hasCutlistDownloader = True


from .EMCStartup import EMCVersion, cleanupSetup, setupKeyResponseValues
from .EMCTasker import emcTasker, emcDebugOut

sz_w = getDesktop(0).size().width()


# Predefined settings:
#  Index 0: Custom should always be the first one:           User edited vlues in the config
#  Index 1: Default should always be the second one:         Default values stored within the ConfigElement
#  Index x: All other entries are specified via the config:  Values are defined in the emc config
#                       Be careful, You have to specify a valid value
#                       None stands for not specified, will be ignored
#			Name (Button),	Column,	ID (Title)
from collections import OrderedDict


predefined_settings = OrderedDict([(_("Custom"), (None, "")),
					(_("Default"), (None, "D")),
					(_("Performance"), (7, "P")),
					(_("Information"), (8, "I"))
				])


def get_predefined_columns():
	return [v[0] for k, v in iter(predefined_settings.items()) if v[0] is not None]


def get_predefined_nameid(column):
	for k, v in iter(predefined_settings.items()):
		if v[0] == column:
			return k, v[1]


def get_predefined_value(key):
	if key in predefined_settings:
		return predefined_settings[key]
	else:
		return predefined_settings[next_predefined_settings()]


def next_predefined_settings(key=""):
	if key not in predefined_settings:
		key = _("Custom")
	pdvcycle = cycle(predefined_settings.items())
	for k, v in pdvcycle:
		if k == key:
			k, v = next(pdvcycle)
			if v[0] is None:
				key = k
			else:
				return k


class EnhancedMovieCenterMenu(ConfigListScreenExt, Screen):
	if sz_w == 1920:
		skin = """
		<screen name="EnhancedMovieCenterMenu" position="center,110" size="1800,930" title="EnhancedMovieCenterMenu">
		<ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/EnhancedMovieCenter/img_fhd/red.png" position="10,5" size="300,70" alphatest="blend"/>
		<ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/EnhancedMovieCenter/img_fhd/green.png" position="310,5" size="300,70" alphatest="blend"/>
		<ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/EnhancedMovieCenter/img_fhd/blue.png" position="610,5" size="300,70" alphatest="blend"/>
		<widget backgroundColor="#9f1313" font="Regular;30" halign="center" name="key_red" position="10,5" foregroundColor="white" shadowColor="black" shadowOffset="-2,-2" size="300,70" transparent="1" valign="center" zPosition="1" />
		<widget backgroundColor="#1f771f" font="Regular;30" halign="center" name="key_green" position="310,5" foregroundColor="white" shadowColor="black" shadowOffset="-2,-2" size="300,70" transparent="1" valign="center" zPosition="1" />
		<widget backgroundColor="#18188b" font="Regular;30" halign="center" name="key_blue" position="610,5" foregroundColor="white" shadowColor="black" shadowOffset="-2,-2" size="300,70" transparent="1" valign="center" zPosition="1" />
		<widget font="Regular;34" halign="right" position="1650,25" render="Label" size="120,40" source="global.CurrentTime">
			<convert type="ClockToText">Default</convert>
		</widget>
		<widget font="Regular;34" halign="right" position="1240,25" render="Label" size="400,40" source="global.CurrentTime" >
			<convert type="ClockToText">Date</convert>
		</widget>
		<eLabel backgroundColor="#818181" position="10,80" size="1780,1" />
		<widget enableWrapAround="1" name="config" itemHeight="45" position="10,90" scrollbarMode="showOnDemand" size="1780,630" />
		<eLabel backgroundColor="#818181" position="10,730" size="1780,1" />
		<widget font="Regular;32" halign="center" position="10,740" render="Label" size="1780,180" source="help" valign="center" />
		</screen>"""
	else:
		skin = """
		<screen name="EnhancedMovieCenterMenu" position="center,80" size="1200,610" title="EnhancedMovieCenterMenu">
		<ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/EnhancedMovieCenter/img/red.png" position="10,5" size="200,40" alphatest="blend"/>
		<ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/EnhancedMovieCenter/img/green.png" position="210,5" size="200,40" alphatest="blend"/>
		<ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/EnhancedMovieCenter/img/blue.png" position="410,5" size="200,40" alphatest="blend"/>
		<widget name="key_red" position="10,5" size="200,40" zPosition="1" font="Regular;20" halign="center" valign="center" backgroundColor="#9f1313" transparent="1" foregroundColor="white" shadowColor="black" shadowOffset="-2,-2" />
		<widget name="key_green" position="210,5" size="200,40" zPosition="1" font="Regular;20" halign="center" valign="center" backgroundColor="#1f771f" transparent="1" foregroundColor="white" shadowColor="black" shadowOffset="-2,-2" />
		<widget name="key_blue" position="410,5" size="200,40" zPosition="1" font="Regular;20" halign="center" valign="center" backgroundColor="#18188b" transparent="1" foregroundColor="white" shadowColor="black" shadowOffset="-2,-2" />
		<widget source="global.CurrentTime" render="Label" position="1130,12" size="60,25" font="Regular;22" halign="right">
			<convert type="ClockToText">Default</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="820,12" size="300,25" font="Regular;22" halign="right">
			<convert type="ClockToText">Format:%A %d. %B</convert>
		</widget>
		<eLabel position="10,50" size="1180,1" backgroundColor="#818181" />
		<widget name="config" itemHeight="30" position="10,55" size="1180,450" enableWrapAround="1" scrollbarMode="showOnDemand" />
		<eLabel position="10,510" size="1180,1" backgroundColor="#818181" />
		<widget source="help" valign="center" render="Label" position="10,513" size="1180,95" font="Regular;20" halign="center" />
		</screen>"""

	def __init__(self, session):
		Screen.__init__(self, session)
		self.skinName = "EnhancedMovieCenterMenu"
		self.skin = EnhancedMovieCenterMenu.skin
		self.screenTitle = _("Setup")

		self["actions"] = ActionMap(["SetupActions", "OkCancelActions", "EMCConfigActions"],
		{
			"ok": self.keyOK,
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"up": self.keyUp,
			"down": self.keyDown,
			"green": self.keySaveNew,
			"blueshort": self.loadPredefinedSettings,
			"bluelong": self.loadDefaultSettings,
			"nextBouquet": self.keyPreviousSection,
			"prevBouquet": self.keyNextSection,
		}, -2)  # higher priority

		self["key_red"] = Button(_("Cancel"))
		self["key_green"] = Button(_("Save"))
		self["key_blue"] = Button()
		self["help"] = StaticText()

		# Key short / long pressed detection
		self.keylong = False

		self.list = []
		self.EMCConfig = []
		self.hasVlcPlayer = os.path.exists("/usr/lib/enigma2/python/Plugins/Extensions/VlcPlayer")
		ConfigListScreenExt.__init__(self, self.list, on_change=self.changedEntry)
		self.needsRestartFlag = False
		self.defineConfig()
		self.createConfig()

		self.reloadTimer = eTimer()
		self.reloadTimer.callback.append(self.createConfig)

		# Override selectionChanged because our config tuples have a size bigger than 2
		def selectionChanged():
			current = self["config"].getCurrent()
			if self["config"].current != current:
				if self["config"].current:
					try:
						self["config"].current[1].onDeselect(self.session)
					except:
						pass
				if current:
					try:
						current[1].onSelect(self.session)
					except:
						pass
				self["config"].current = current
			for x in self["config"].onSelectionChanged:
				try:
					x()
				except:
					pass
		self["config"].selectionChanged = selectionChanged
		self["config"].onSelectionChanged.append(self.updateHelp)

		#Todo Remove if there is another solution, maybe thinkabout xml
		# config.EMC.movie_finished_clean.addNotifier(self.changedEntry, initial_call=False, immediate_feedback=True)

	def defineConfig(self):

		self.section = 400 * "¯"

		#          _config list entry
		#          _                                                  , config element
		#          _                                                  ,                                     , function called on save
		#          _                                                  ,                                     ,                       , function called if user has pressed OK
		#          _                                                  ,                                     ,                       ,                       , usage setup level from E2
		#          _                                                  ,                                     ,                       ,                       ,   0: simple+
		#          _                                                  ,                                     ,                       ,                       ,   1: intermediate+
		#          _                                                  ,                                     ,                       ,                       ,   2: expert+
		#          _                                                  ,                                     ,                       ,                       ,       , depends on relative parent entries
		#          _                                                  ,                                     ,                       ,                       ,       ,   parent config value < 0 = true
		#          _                                                  ,                                     ,                       ,                       ,       ,   parent config value > 0 = false
		#          _                                                  ,                                     ,                       ,                       ,       ,             , _context sensitive help text
		#          _                                                  ,                                     ,                       ,                       ,       ,             ,                                                          , performance value
		#          _                                                  ,                                     ,                       ,                       ,       ,             ,                                                          ,                   , information value
		#          _ 0                                                , 1                                   , 2                     , 3                     , 4     , 5           , 6                                                        , 7                 , 8
		self.EMCConfig = [
			(self.section, _("GENERAL"), None, None, 0, [], "", None, None),
			(_("About"), config.EMC.fake_entry, None, self.showInfo, 0, [], _("Opens the About dialog box."), None, None),
			(_("Disable EMC"), config.EMC.ml_disable, self.needsRestart, None, 1, [], _("Disable EMC (the movie list) completely.\nSome functions like timer list cleaning, trashcan cleanup and auto-restart remain active in the background."), None, None),
			(_("Start EMC with"), config.EMC.movie_launch, self.launchListSet, None, 0, [], _("Select the button that opens EMC."), None, None),
			(_("Show plugin config in extensions menu"), config.EMC.extmenu_plugin, self.needsRestart, None, 0, [], _("Show or hide the EMC setup in the extensions menu.\nThe extensions menu is normally opened with the blue button."), None, None),
			(_("Show EMC in main menu"), config.EMC.mainmenu_list, self.needsRestart, None, 0, [], _("Show or hide EMC in the main menu."), None, None),
			(_("Show EMC in extensions menu"), config.EMC.extmenu_list, self.needsRestart, None, 0, [], _("Show or hide EMC in the extensions menu.\nThe extensions menu is normally opened with the blue button."), None, None),

			(self.section, _("KEYMAPPING"), None, None, 0, [], "", None, None),
			(_("Bouquet buttons behaviour"), config.EMC.bqt_keys, None, None, 0, [], _("Select what the bouquet buttons do in the movie list: jump to the beginning or end of the list, skip a number of entries or change the folder."), None, None),
			(_("List entries to skip"), config.EMC.list_skip_size, None, None, 0, [], _("Number of list entries the bouquet buttons jump over at once.\nOnly used when 'Bouquet buttons behaviour' is set to 'Skip'."), None, None),
			(_("Red button function"), config.EMC.movie_redfunc, None, None, 0, [], _("A selection of functions can be assigned to the red button."), None, None),
			(_("Long Red button function"), config.EMC.movie_longredfunc, None, None, 0, [], _("A selection of functions can be assigned to the red button (long press)."), None, None),
			#(  _("Green button function")                         , config.EMC.movie_greenfunc          , None                  , None                  , 0     , []          , _("HELP_Green button function")                          , None              , None ),
			(_("Yellow button function"), config.EMC.movie_yellowfunc, None, None, 0, [], _("A selection of functions can be assigned to the yellow button."), None, None),
			(_("Long Yellow button function"), config.EMC.movie_longyellowfunc, None, None, 0, [], _("A selection of functions can be assigned to the yellow button (long press)."), None, None),
			(_("Blue button function"), config.EMC.movie_bluefunc, None, None, 0, [], _("A selection of functions can be assigned to the blue button."), None, None),
			(_("Long Blue button function"), config.EMC.movie_longbluefunc, None, None, 0, [], _("A selection of functions can be assigned to the blue button (long press)."), None, None),
			(_("LongInfo Button"), config.EMC.InfoLong, None, None, 0, [], _("A selection of functions can be assigned to the info button (long press)."), None, None),

			(self.section, _("AUTOSTART"), None, None, 0, [], "", None, None),
			(_("daily auto-start"), config.EMC.restart, self.autoRestartInfo, self.autoRestartInfo, 1, [], _("Select what the receiver does automatically once a day."), None, None),
			(_("auto-start window begin"), config.EMC.restart_begin, None, None, 1, [-1], _("Begin of the time window for the automatic restart."), None, None),
			(_("auto-start window end"), config.EMC.restart_end, None, None, 1, [-2], _("End of the time window for the automatic restart."), None, None),
			(_("Force standby after auto-restart"), config.EMC.restart_stby, None, None, 1, [-3], _("The receiver is put into standby after an automatic restart."), None, None),

			(self.section, _("MOVIE HOME"), None, None, 0, [], "", None, None),
			(_("Movie home at start"), config.EMC.CoolStartHome, None, None, 0, [], _("EMC always starts in the 'Movie home' directory.\nOtherwise EMC opens the last used directory."), "false", None),
			(_("Default sort mode"), config.EMC.moviecenter_sort, None, None, 0, [], _("Select the sort order of the movie list when EMC is started."), None, None),

			(_("Movie home home path"), config.EMC.movie_homepath, self.validatePath, self.openLocationBox, 0, [], _("Set the path of your 'Movie home' directory."), None, None),
			(_("EMC path access limit"), config.EMC.movie_pathlimit, self.validatePath, self.openLocationBox, 1, [], _("Limits how far you can navigate up from 'Movie home' in the directory tree.\nWith 'Directory up' in the EMC menu it is still possible to go beyond this limit."), None, None),

			(_("Cursor predictive move after selection"), config.EMC.moviecenter_selmove, None, None, 0, [], _("After selecting an entry with the VIDEO/PVR button the cursor moves in the direction specified here.\nWith 'up/down' the cursor follows the last direction used."), None, None),

			(self.section, _("DISPLAY-SETTINGS"), None, None, 0, [], "", None, None),
			(_("Show symlinks"), config.EMC.symlinks_show, None, None, 0, [], _("Show or hide symlinks in the movie list."), None, True),
			(_("Show directories"), config.EMC.directories_show, None, None, 0, [], _("Show or hide directories in the movie list."), None, True),
			(_("Show directories within movielist"), config.EMC.directories_ontop, None, None, 0, [-1], _("Directories are sorted in between the movies instead of being shown at the beginning of the movie list."), False, True),
			(_("Configured directories at the top of movielist"), config.EMC.cfgtopdir_enable, None, None, 0, [-2, -1], _("The directories listed in '/etc/enigma2/emc-topdir.cfg' are shown at the beginning of the movie list."), False, True),
			(_("Show directories information"), config.EMC.directories_info, None, None, 0, [-3], _("Show the number of recordings and/or the used disk space of the directories."), "", "CS"),
			(_("Text shown for initially unknown file count"), config.EMC.count_default_text, None, None, 0, [-4, -1], _("Text shown for a directory as long as the number of files is not known yet."), None, None),
			(_("Text shown for initially unknown count and size"), config.EMC.count_size_default_text, None, None, 0, [-5, -2], _("Text shown for a directory as long as the number of files and the used disk space are not known yet."), None, None),
			(_("Text shown for initially unknown directory size"), config.EMC.size_default_text, None, None, 0, [-6, -3], _("Text shown for a directory as long as the used disk space is not known yet."), None, None),
			(_("Icon shown for initially unknown count / size"), config.EMC.count_size_default_icon, None, None, 0, [-7, -4], _("Show an icon instead of the text as long as the number of files and/or the used disk space of a directory are not known yet."), None, None),
			(_("Show directory size in skin"), config.EMC.directories_size_skin, None, None, 0, [], _("Show the size of the selected directory in the info area of the skin."), None, None),

			(_("Show Latest Recordings directory"), config.EMC.latest_recordings, None, None, 0, [], _("Show a virtual directory with the latest recordings in 'Movie home'.\nIt also contains the recordings from the subdirectories of 'Movie home'."), None, True),
			(_("Latest Recordings directory limit"), config.EMC.latest_recordings_limit, None, None, 0, [-1], _("Maximum age of the recordings shown in the 'Latest Recordings' directory."), None, True),
			(_("Latest Recordings directory use emc-noscan.cfg"), config.EMC.latest_recordings_noscan, None, None, 0, [-2], _("Leave out the directories listed in '/etc/enigma2/emc-noscan.cfg' when the 'Latest Recordings' directory is created."), None, True),
			(_("Show VLC directory"), config.EMC.vlc, None, None, 0, [], _("Show a VLC directory if the VLC player plugin is installed."), None, True),
			(_("Show Bookmarks in movielist"), config.EMC.bookmarks, None, None, 0, [], _("Select which bookmarks are shown in the movie list."), "No", "Both"),
			(_("Use cache for files and directories"), config.EMC.files_cache, None, None, 0, [], _("Keep the content of directories that were already read in memory.\nThe movie list opens faster and sleeping disks are not woken up."), True, None),
			(_("Minimum file cache limit (0=cache everything)"), config.EMC.min_file_cache_limit, None, None, 0, [-1], _("Only directories with more entries than specified here are kept in the cache."), None, False),
			(_("Cache recording information (useful for network shares)"), config.EMC.meta_cache, None, None, 0, [], _("Save title, description and length of the recordings in a file on the receiver.\nThis way large directories, especially on network shares, open quickly even after a restart."), None, None),
			(_("Show experimental options"), config.EMC.show_experimental_options, None, None, 0, [], _("Show experimental options that prevent devices (hard disks, NAS) from being woken up."), None, False),
			(_("Don't auto scan size of dirs from emc-noscan.cfg"), config.EMC.dir_info_usenoscan, None, None, 0, [-1], _("The size of the directories listed in '/etc/enigma2/emc-noscan.cfg' is not determined automatically."), None, False),
			(_("Limit file operations in dirs from emc-noscan.cfg"), config.EMC.limit_fileops_noscan, None, None, 0, [-2], _("Avoid file operations in the directories listed in '/etc/enigma2/emc-noscan.cfg' while the device is in standby."), None, False),
			(_("After file OPs only re-scan affected dirs"), config.EMC.rescan_only_affected_dirs, None, None, 0, [-3], _("After file operations only the directories that were affected are scanned again."), None, False),
			(_("Wake device when entering dir from emc-noscan.cfg"), config.EMC.noscan_wake_on_entry, None, None, 0, [-4], _("Wake up the device when a directory listed in '/etc/enigma2/emc-noscan.cfg' is entered."), None, False),
			(_("Check for dead links"), config.EMC.check_dead_links, None, None, 0, [-5], _("Select when EMC checks for dead links.\nFewer checks help to keep external disks in standby, but files that no longer exist may still be shown."), None, None),

			(self.section, _("DVD / BLU-RAY / FOLDERS"), None, None, 1, [], "", None, None),
			(_("Hide configured entries"), config.EMC.cfghide_enable, None, None, 1, [], _("Hide the files and directories listed in '/etc/enigma2/emc-hide.cfg'.\nChanging this setting requires a GUI restart!"), True, True),
			(_("Scan for DVD structures"), config.EMC.check_dvdstruct, None, None, 1, [], _("Search directories for DVD structures.\nDisabling this can avoid an unwanted wake-up of hard disks or network drives."), False, True),
			(_("Scan for movie structures"), config.EMC.check_moviestruct, None, None, 1, [], _("Search directories for movie structures.\nDisabling this can avoid an unwanted wake-up of hard disks or network drives."), False, True),
			(_("Scan for bluray structures"), config.EMC.check_blustruct, None, None, 1, [], _("Search directories for Blu-ray structures.\nDisabling this can avoid an unwanted wake-up of hard disks or network drives."), False, True),
			(_("Scan for bluray structures in .iso"), config.EMC.check_blustruct_iso, None, None, 0, [], _("Search .iso files for Blu-ray structures.\nDisabling this can avoid an unwanted wake-up of hard disks or network drives."), False, True),
			(_("Suppress scan in selected folders"), config.EMC.cfgscan_suppress, None, None, 1, [], _("Do not search the directories listed in '/etc/enigma2/emc-noscan.cfg' for media structures (e.g. DVD).\nThis can avoid an unwanted wake-up of hard disks or network drives. Changing this setting requires a GUI restart!"), True, True),
			(_("Scan linked folders"), config.EMC.scan_linked, None, None, 1, [], _("Also search linked directories (symlinks) for media structures (e.g. DVD).\nDisabling this can avoid an unwanted wake-up of hard disks or network drives."), False, True),

			(self.section, _("OTHER"), None, None, 0, [], "", None, None),
			(_("Try to load titles from .meta files"), config.EMC.movie_metaload, None, None, 0, [], _("The title is loaded from the .meta file if available, otherwise it is taken from the file name.\n(If .meta and .eit are enabled, the .meta file is read first.)"), False, True),
			(_("Try to load extra title and more from .meta files"), config.EMC.movie_metaload_all, None, None, 0, [-1], _("Load additional information for the title, e.g. the episode title, from the .meta file."), "no", "title"),
			(_("Try to load titles from .eit files"), config.EMC.movie_eitload, None, None, 0, [], _("The title is loaded from the .eit file if available, otherwise it is taken from the file name.\n(If .meta and .eit are enabled, the .meta file is read first.)"), False, True),
			(_("Replace special chars in title"), config.EMC.replace_specialchars, None, None, 2, [], _("Replace underscores and dots in titles with spaces."), False, None),
			(_("Show Movie Format"), config.EMC.movie_show_format, None, None, 0, [], _("The file extension (file format) is appended to the title."), False, True),
			(_("Show Cut-Nr if exist"), config.EMC.movie_show_cutnr, None, None, 0, [], _("If the receiver restarts during a recording, the recording is continued in a new file with a number at the end of the file name.\nWith this option the number is appended to the title."), False, True),
			(_("Resolve links and show real path"), config.EMC.movie_real_path, None, None, 0, [], _("Links are resolved and the real path is shown as extended description.\nDisable this option if you have problems with the spinner or with a NAS being woken up."), False, True),
			(_("Show Path if no extended description available"), config.EMC.show_path_extdescr, None, None, 0, [], _("Show the path if no extended description is available."), False, True),
		]

		self.EMCConfig.extend(
		[
			(self.section, _("PLAYBACK"), None, None, 0, [], "", None, None),
			(_("Show message if file added to playlist"), config.EMC.playlist_message, None, None, 0, [], _("Show a message whether a file could be added to the playlist or not."), None, None),
			(_("No resume below 10 seconds"), config.EMC.movie_ignore_firstcuts, None, None, 1, [], _("Ignore a resume position within the first 10 seconds.\nIf playback is stopped during the first 10 seconds, no resume is offered the next time."), None, None),
			(_("Jump to first mark when playing movie"), config.EMC.movie_jump_first_mark, None, None, 1, [], _("Jump automatically to the first marker if it is located at the beginning of the recording.\n(This can help to skip the lead time automatically.)"), None, None),
			(_("Rewind finished movies before playing"), config.EMC.movie_rewind_finished, None, None, 1, [], _("A recording that was already watched to the end is played from the beginning the next time."), None, None),
			(_("Always save last played progress as marker"), config.EMC.movie_save_lastplayed, None, None, 1, [], _("The current position is saved as a marker every time playback is stopped.\nLater you can jump to these markers with the < and > buttons, independent of the resume function."), None, None),
			(_("Zap to channel after record EOF"), config.EMC.record_eof_zap, None, None, 1, [], _("If the end of a running recording is reached during playback, e.g. by fast forward or by skipping, EMC is closed and the live channel of the recording is shown."), None, None),
			(_("Show real length of running records"), config.EMC.record_show_real_length, None, None, 1, [], _("Show the actual length of recordings that are still running."), None, True),
		]
		)
		if hasCutlistDownloader:
			self.EMCConfig.append(
			(_("Download cutlist from Cutlist.at"), config.EMC.cutlist_at_download, None, None, 1, [], _("Download a cut list for the recording from Cutlist.at."), False, True),
		)
		self.EMCConfig.extend(
		[
			(self.section, _("TRASHCAN"), None, None, 0, [], "", None, None),
			(_("Trashcan enable"), config.EMC.movie_trashcan_enable, None, self.openLocationBox, 0, [], _("Use a trashcan. Deleted files are moved to the trashcan directory first.\nWithout the trashcan files are deleted immediately after a confirmation."), None, None),
			(_("Trashcan path"), config.EMC.movie_trashcan_path, self.validatePath, self.openLocationBox, 0, [-1], _("Set the path of the trashcan.\nIf the trashcan is enabled, deleted files are moved to this directory."), None, None),
			(_("Show trashcan directory"), config.EMC.movie_trashcan_show, None, None, 0, [-2], _("Show the trashcan directory in the movie list.\n(The trashcan can always be opened with the EMC menu, even if it is hidden.)"), None, True),
			(_("Show trashcan information"), config.EMC.movie_trashcan_info, None, None, 0, [-3, -1], _("Show the number of recordings and/or the used disk space of the trashcan."), "", "CS"),
			(_("Delete validation"), config.EMC.movie_delete_validation, None, None, 0, [-4], _("Ask for confirmation before files are moved to the trashcan.\nDeleting files permanently always requires a confirmation."), None, None),

			(_("Enable daily trashcan cleanup"), config.EMC.movie_trashcan_clean, self.trashCleanupSetup, None, 0, [-5], _("Once a day EMC deletes the files that have been in the trashcan longer than specified below."), None, None),
			(_("Daily cleanup time"), config.EMC.movie_trashcan_ctime, None, None, 0, [-6, -1], _("Time of day when the old files in the trashcan are deleted."), None, None),
			(_("How many days files may remain in trashcan"), config.EMC.movie_trashcan_limit, None, None, 0, [-7, -2], _("Number of days files remain in the trashcan before they are deleted permanently."), None, None),
			(_("Move finished movies in trashcan"), config.EMC.movie_finished_clean, None, None, 2, [-8, -3], _("Move all watched recordings in 'Movie home' and its subdirectories to the trashcan when they have reached the age specified below."), None, None),
			(_("Age of finished movies in movie folder (days)"), config.EMC.movie_finished_limit, None, None, 2, [-9, -4, -1], _("Number of days watched recordings remain in 'Movie home' before they are moved to the trashcan."), None, None),

			(self.section, _("MOVIE LIST"), None, None, 0, [], "", None, None),
			(_("Display directory reading text"), config.EMC.moviecenter_loadtext, None, None, 1, [], _("Show the message 'Reading directory...' while a directory is being read."), None, None),
			(_("EMC always reload after open"), config.EMC.movie_reload, None, None, 1, [], _("The directory is read again every time EMC is opened.\n(Otherwise the list from the last time is shown.)"), False, None),
			(_("EMC re-open list after STOP-press"), config.EMC.movie_reopen, None, None, 1, [], _("When playback is stopped, the EMC movie list is shown again.\n(Otherwise you return to live TV.)"), None, None),
			(_("EMC re-open list after Movie end"), config.EMC.movie_reopenEOF, None, None, 1, [], _("When a recording has been played to the end, the EMC movie list is shown again.\n(Otherwise you return to live TV.)"), None, None),

			(_("Leave Movie with Exit"), config.EMC.movie_exit, None, None, 0, [], _("Playback can be stopped with the EXIT button in addition to the STOP button."), None, None),

			(_("Hide movies being moved"), config.EMC.movie_hide_mov, None, None, 1, [], _("The recording is hidden from the movie list while it is being moved.\n(It is moved in the background in any case.)"), None, None),
			(_("Hide movies being deleted"), config.EMC.movie_hide_del, None, None, 1, [], _("The recording is hidden from the movie list while it is being deleted.\n(It is deleted in the background in any case.)"), None, None),

			(_("Enable remote recordings"), config.EMC.remote_recordings, None, None, 1, [], _("Detect recordings another receiver is making on a shared volume.\nThese recordings are shown with their own icon."), False, None),
			(_("Automatic timers list cleaning"), config.EMC.timer_autocln, None, None, 1, [], _("Finished timers are removed from the timer list automatically."), None, None),

			(self.section, _("LANGUAGE"), None, None, 1, [], "", None, None),
			(_("Enable playback auto-subtitling"), config.EMC.autosubs, None, None, 1, [], _("Select the subtitles automatically by the languages set below."), None, None),
			(_("Primary playback subtitle language"), config.EMC.sublang1, None, None, 1, [-1], _("First subtitle language to be selected, if available."), None, None),
			(_("Secondary playback subtitle language"), config.EMC.sublang2, None, None, 1, [-2], _("Second subtitle language to be selected, if available."), None, None),
			(_("Tertiary playback subtitle language"), config.EMC.sublang3, None, None, 1, [-3], _("Third subtitle language to be selected, if available."), None, None),
			(_("Enable playback auto-language selection"), config.EMC.autoaudio, None, None, 1, [], _("Select the audio track automatically by the languages set below."), None, None),
			(_("Enable playback AC3-track first"), config.EMC.autoaudio_ac3, None, None, 1, [-1], _("Prefer AC3 tracks when an audio track is selected automatically."), None, None),
			(_("Primary playback audio language"), config.EMC.audlang1, None, None, 1, [-2], _("First audio language to be selected, if available."), None, None),
			(_("Secondary playback audio language"), config.EMC.audlang2, None, None, 1, [-3], _("Second audio language to be selected, if available."), None, None),
			(_("Tertiary playback audio language"), config.EMC.audlang3, None, None, 1, [-4], _("Third audio language to be selected, if available."), None, None),

			(self.section, _("DELAYS"), None, None, 2, [], "", None, None),
			(_("Description field update delay"), config.EMC.movie_descdelay, None, None, 2, [], _("Delay before the description is shown in the movie list.\n(Speeds up scrolling with the up/down buttons, because the description is only loaded after this delay.)"), None, None),
			(_("Key period value (50-900)"), config.EMC.key_period, setupKeyResponseValues, None, 2, [], _("Time between two repetitions while a button is held down."), None, None),
			(_("Key repeat value (250-900)"), config.EMC.key_repeat, setupKeyResponseValues, None, 2, [], _("Time until the repetition starts when a button is held down."), None, None),

			(self.section, _("SKIN-SETTINGS"), None, None, 0, [], "", None, None),
			(_("Use original EMC-skin (needs reopen)"), config.EMC.use_orig_skin, None, None, 0, [], _("Use the original EMC skin instead of the active skin.\nEMC has to be reopened afterwards."), None, None),
			(_("Style for original EMC-skin (needs reopen)"), config.EMC.skinstyle, None, None, 0, [-1], _("Select the layout of the original EMC skin.\nEMC has to be reopened afterwards."), None, None),

			(_("Listbox is skin able"), config.EMC.skin_able, None, None, 0, [], _("Use the look of the movie list from the active skin if available (only <widget name=\"list\">).\nOtherwise the settings of the EMC setup are used."), None, None),

			(_("Date format"), config.EMC.movie_date_format, None, None, 0, [], _("Select the format of the date shown for each recording in the movie list, or hide the date."), None, None),
			(_("Horizontal alignment for date"), config.EMC.movie_date_position, None, None, 0, [], _("Select whether the date is aligned left, centered or right."), None, None),
			(_("Horizontal alignment for count / size"), config.EMC.count_size_position, None, None, 0, [], _("Select whether number, size or description of the directories and the trashcan are aligned left, centered or right."), None, None),

			(_("Show movie icons"), config.EMC.movie_icons, None, None, 0, [], _("Show a matching icon in front of each recording in the movie list."), False, True),
			(_("Show link arrow"), config.EMC.link_icons, None, None, 0, [-1], _("Show an arrow for symlinks."), False, True),

			(_("Show movie picons"), config.EMC.movie_picons, None, None, 0, [], _("Show the picon of the channel next to the movie title."), None, None),
			(_("Position movie picons"), config.EMC.movie_picons_pos, None, None, 0, [7, -1], _("Select where the picons are shown."), None, None),
			(_("Own Path to movie picons"), config.EMC.movie_picons_path_own, None, None, 0, [-2], _("Use your own path for the picons."), None, None),
			(_("Path to movie picons"), config.EMC.movie_picons_path, None, self.openLocationBox, 0, [-3, -1], _("Set the path where the picons are stored."), None, None),

			(_("Show movie progress"), config.EMC.movie_progress, None, None, 0, [], _("Show how much of a recording was watched, as a progress bar or in percent.\nWith 'Movie Color' the progress is only shown by the color of the icon and the text."), "", "PB"),
			(_("Short watching percent"), config.EMC.movie_watching_percent, None, None, 0, [-1], _("Percentage from which a movie counts as partially watched.\nThe color of the progress display changes then."), None, None),
			(_("Finished watching percent"), config.EMC.movie_finished_percent, None, None, 0, [-2], _("Percentage from which a movie counts as watched.\nThe color of the progress display changes then."), None, None),
			(_("Default color for unwatched movie"), config.EMC.color_unwatched, None, None, 0, [-3], _("Sets the default color for unwatched movies."), None, None),
			(_("Default color for partially watched movie"), config.EMC.color_watching, None, None, 0, [-4], _("Sets the default color for partially watched movies."), None, None),
			(_("Default color for watched movie"), config.EMC.color_finished, None, None, 0, [-5], _("Sets the default color for watched movies."), None, None),
			(_("Default color for recording movie"), config.EMC.color_recording, None, None, 0, [-6], _("Sets the default color for running recordings."), None, None),
			(_("Default color for highlighted movie"), config.EMC.color_highlight, None, None, 0, [-7], _("Sets the default color for the highlighted movie."), None, None),
			(_("Mark new recordings with a star"), config.EMC.mark_latest_files, None, None, 0, [], _("Mark recordings that are less than one day old and have not been watched yet with a star."), False, True),
			(_("Show Cover"), config.EMC.movie_cover, None, None, 0, [], _("Show covers if available."), False, None),
			(_("Cover delay in ms"), config.EMC.movie_cover_delay, None, None, 0, [-1], _("Delay before the cover is shown.\nThis way covers are not loaded while you are scrolling through the movie list."), 1000, None),

			(_("Show fallback cover"), config.EMC.movie_cover_fallback, None, None, 0, [-2], _("Show a default cover if no cover is available."), None, None),
		]
		)

		self.EMCConfig.extend(
		[
			(_("Cover background"), config.EMC.movie_cover_background, None, None, 0, [-3], _("Select the background of the cover."), None, None),
		]
		)

		self.EMCConfig.extend(
		[
			(_("Show movie preview"), config.EMC.movie_preview, None, None, 0, [], _("Play the selected recording in the MiniTV after the delay set below."), False, None),
			(_("Movie preview delay in ms"), config.EMC.movie_preview_delay, None, None, 0, [-1], _("Delay before the movie preview starts.\nThis way the preview does not start while you are scrolling through the movie list, and a cover can be shown first."), 3000, None),
			(_("Start movie preview before last position"), config.EMC.movie_preview_offset, None, None, 0, [-2], _("The movie preview starts this number of seconds before the last playback position."), None, None),
			(_("Hide MiniTV"), config.EMC.hide_miniTV, None, None, 0, [], _("Select in which situations the MiniTV is hidden."), "never", "never"),
			(_("Hide MiniTV if Cover is shown"), config.EMC.hide_miniTV_cover, None, None, 0, [], _("Hide the MiniTV in the background while a cover is shown."), None, None),
		]
		)

		self.EMCConfig.extend(
		[
			(_("Method of hiding MiniTV"), config.EMC.hide_miniTV_method, None, None, 0, [], _("If movies are played with a distorted aspect ratio, it can help not to stop live TV but to reduce the MiniTV to a single pixel."), "stopService", "stopService"),
		]
		)

		self.EMCConfig.extend(
		[
			(self.section, _("AUDIO METADATA"), None, None, 0, [], "", None, None),
		]
		)

		self.EMCConfig.extend(
		[
			(_("Show audio metadata"), config.EMC.mutagen_show, None, None, 0, [], _("Show the metadata (tags) of audio files in the movie list."), None, None),
		]
		)

		self.EMCConfig.extend(
		[
			(self.section, _("DEBUG"), None, None, 2, [], "", None, None),
			(_("Enable EMC debug output"), config.EMC.debug, self.dbgChange, None, 2, [], _("Enable the debug output of EMC. The log file is saved in the 'EMC output directory'.\nONLY ENABLE THIS FOR TROUBLESHOOTING!"), False, None),
			(_("EMC output directory"), config.EMC.folder, self.validatePath, self.openLocationBox, 2, [-1], _("Select the directory for the debug log file."), None, None),
			(_("Debug output file name"), config.EMC.debugfile, None, None, 2, [-2], _("File name of the debug log file."), None, None),
		]
		)

	def createConfig(self):
		list = []
		pds = get_predefined_columns()
		pdname = ""
		for i, conf in enumerate(self.EMCConfig):
			# Skip it only here, the parent entries are relative positions in EMCConfig
			if conf[1] is config.EMC.vlc and not self.hasVlcPlayer:
				continue
			# 0 entry text
			# 1 variable
			# 2 validation
			# 3 pressed ok
			# 4 setup level
			# 5 parent entries
			# 6 help text
			# Config item must be valid for current usage setup level
			if config.usage.setup_level.index >= conf[4]:
				# Parent entries must be true
				for parent in conf[5]:
					if parent < 0:
						if not self.EMCConfig[i + parent][1].value:
							break
					elif parent > 0:
						if self.EMCConfig[i - parent][1].value:
							break
				else:
					# Loop fell through without a break
					if conf[0] == self.section:
						if len(list) > 1:
							list.append(getConfigListEntry("", config.EMC.fake_entry, None, None, 0, [], ""))
						list.append(getConfigListEntry(conf[1]))
						list.append(getConfigListEntry(conf[0]))
					else:
						list.append(getConfigListEntry(conf[0], conf[1], conf[2], conf[3], conf[4], conf[5], conf[6]))  # not needed conf[7], conf[8]
					# Check for predefined config match
					for i, pd in enumerate(pds[:]):
						if conf[pd] is not None:
							#print conf[1].value, conf[pd]
							if conf[1].value != conf[pd]:
								# Settings are not equal: Delete it, because we don't have to test the rest of the config elements
								pds.remove(pd)
								continue
		self.list = list
		self["config"].setList(self.list)
		if pds:
			pdname, id = get_predefined_nameid(pds[0])
			self.setTitle(self.screenTitle + " <" + id + ">")
		else:
			self.setTitle(self.screenTitle)
		self["key_blue"].setText(next_predefined_settings(pdname))

	def loadPredefinedSettings(self):
		#WORKAROUND E2 doesn't send dedicated short or long pressed key events
		if self.keylong:
			self.keylong = False
		# Load next predefined values, Button text indicates already the next values
		column, id = get_predefined_value(self["key_blue"].getText())
		# Refresh is done implizit on change
		for conf in self.EMCConfig:
			#print conf
			# None values will be ignored
			if conf[column] is not None:
				#print conf[1].value, conf[column]
				conf[1].value = conf[column]
		self.createConfig()

	def loadDefaultSettings(self):
		self.keylong = True
		self.session.openWithCallback(self.loadDefaultSettingsCB, MessageBox, _("Load default settings will overwrite all settings, really load them?"), MessageBox.TYPE_YESNO)

	def loadDefaultSettingsCB(self, result):
		if result:
			# Refresh is done implizit on change
			for conf in self.EMCConfig:
				if len(conf) > 1 and conf[0] != self.section:
					conf[1].value = conf[1].default
			self.createConfig()

	def changedEntry(self, addNotifierDummy=None):
		if self.reloadTimer.isActive():
			self.reloadTimer.stop()
		self.reloadTimer.start(50, True)

	def updateHelp(self):
		cur = self["config"].getCurrent()
		self["help"].text = cur and cur[6] or ""

	def autoRestartInfo(self, dummy=None):
		emcTasker.ShowAutoRestartInfo()

	def dbgChange(self, element):
		if element.value is True:
			pass
		else:
			emcTasker.shellExecute("rm -f " + os.path.join(config.EMC.folder.value, config.EMC.debugfile.value))

	def dirSelected(self, res):
		if res is not None:
			res = os.path.normpath(res)
			self["config"].getCurrent()[1].value = res

	def keyOK(self):
		try:
			current = self["config"].getCurrent()
			current and current[3](current[1])
		except:
			pass

	def keySaveNew(self):
		config.EMC.needsreload.value = True

		if isinstance(config.EMC.movie_finished_clean.notifiers, dict):
			if hasattr(config.EMC.movie_finished_clean, "clearNotifiers"):
				config.EMC.movie_finished_clean.clearNotifiers()
			else:
				config.EMC.movie_finished_clean.notifiers = {}
		elif isinstance(config.EMC.movie_finished_clean.notifiers, list):
			if hasattr(config.EMC.movie_finished_clean, "clearNotifiers"):
				config.EMC.movie_finished_clean.clearNotifiers()
			else:
				config.EMC.movie_finished_clean.notifiers = []

		for i, entry in enumerate(self.list):
			if len(entry) > 1:
				if entry[1].isChanged():
					if entry[2] is not None:
						# execute value changed -function
						if entry[2](entry[1]) is not None:
							# Stop exiting, user has to correct the config
							config.EMC.movie_finished_clean.addNotifier(self.changedEntry, initial_call=False, immediate_feedback=True)
							return
					# Check parent entries
					for parent in entry[5]:
						try:
							if self.list[i + parent][2] is not None:
								# execute parent value changed -function
								if self.list[i + parent][2](self.EMCConfig[i + parent][1]) is not None:
									# Stop exiting, user has to correct the config
									config.EMC.movie_finished_clean.addNotifier(self.changedEntry, initial_call=False, immediate_feedback=True)
									return
						except:
							continue
					entry[1].save()
		configfile.save()
		if self.needsRestartFlag:
			self.session.open(MessageBox, _("Some settings changes require GUI restart to take effect."), MessageBox.TYPE_INFO, 10)
		self.close()

	def cancelConfirm(self, result):
		if not result:
			return

		if isinstance(config.EMC.movie_finished_clean.notifiers, dict):
			config.EMC.movie_finished_clean.notifiers = {}
		elif isinstance(config.EMC.movie_finished_clean.notifiers, list):
			config.EMC.movie_finished_clean.notifiers = []

		for x in self["config"].list:
			if len(x) > 1:
				x[1].cancel()
		self.close()

	def launchListSet(self, element):
		if element is not None:
			self.needsRestart()

	def needsRestart(self, dummy=None):
		self.needsRestartFlag = True

	def openLocationBox(self, element):
		try:
			if element:
				path = os.path.normpath(element.value)
				self.session.openWithCallback(
					self.dirSelected,
					LocationBox,
						windowTitle=_("Select Location"),
						text=_("Choose directory"),
						currDir=str(path) + "/",
						bookmarks=config.movielist.videodirs,
						autoAdd=False,
						editDir=True,
						inhibitDirs=["/bin", "/boot", "/dev", "/etc", "/lib", "/proc", "/sbin", "/sys", "/var"],
						minFree=100)
		except:
			pass

	def showRestart(self):
		emcTasker.ShowAutoRestartInfo()

	def showInfo(self, dummy=None):
		self.session.open(MessageBox, "Enhanced Movie Center " + EMCVersion + "\n\n(c) 2012-2021 " + _("by\nCoolman, betonme, Swiss-MAD & the many other volunteers."), MessageBox.TYPE_INFO)

	def validatePath(self, element):
		element.value = os.path.normpath(element.value)
		if not os.path.exists(element.value):
			self.session.open(MessageBox, _("Given path %s does not exist. Please change.") % element.value, MessageBox.TYPE_ERROR)
			return False

	def trashCleanupSetup(self, dummy=None):
		if not os.path.exists(config.EMC.movie_trashcan_path.value):
			try:
				os.makedirs(config.EMC.movie_trashcan_path.value)
			except Exception as e:
				self.session.open(MessageBox, _("Trashcan create failed. Check mounts and permissions."), MessageBox.TYPE_ERROR)
				emcDebugOut("[EMCMS] trashcanCreate exception:\n" + str(e))
		cleanupSetup()
