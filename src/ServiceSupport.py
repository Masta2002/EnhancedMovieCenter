#
# Copyright (C) 2011 betonme, 2023 pjsharp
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
from datetime import datetime
import os

from enigma import eServiceCenter, iServiceInformation

from Components.config import config

from .CommonSupport import getInfoFile, readPlaylist
from .CutListSupport import CutList
from .EMCFileCache import movieFileCache
from .EMCMetaCache import metaCache
from .EMCMountPoints import mountPoints
from .EMCTasker import emcDebugOut
from .RecordingsControl import getRecording


instance = None


class ServiceCenter:
	def __init__(self):
		global instance
		instance = eServiceCenter.getInstance()
		instance.info = self.info

	@staticmethod
	def getInstance():
		global instance
		if instance is None:
			ServiceCenter()
		return instance

	def info(self, service):
		if service:
			return ServiceInfo(service)
		else:
			return None


class ServiceInfo:
	def __init__(self, service):
		self.service = service
		self.serviceHandler = eServiceCenter.getInstance()
		self.info = self.serviceHandler and self.serviceHandler.info(service)
		self.path = service.getPath()
		# The listing the movie list was built from knows whether an entry is a file or a directory
		isfile, isdir = movieFileCache.knownType(self.path)
		self.isfile = os.path.isfile(self.path) if isfile is None else isfile
		self.isdir = (not self.isfile and os.path.isdir(self.path)) if isdir is None else isdir
		self.idleAutomount = None
		self.event = ServiceEvent(service, self)

	def isIdleAutomount(self):
		# A directory the automounter has not mounted. Looking into it would mount it.
		if self.idleAutomount is None:
			self.idleAutomount = bool(self.isdir and mountPoints.hasAutomounts() and mountPoints.isIdleAutomount(movieFileCache.realPath(self.path)))
		return self.idleAutomount

	def getName(self, service):
		return self.info and self.info.getName(service) or ""

	def getLength(self, service):
		return self.event and self.event.getLength() or 0

	def getInfoString(self, service, type):
		return self.info and self.info.getInfoString(service, type) or ""

	def getEvent(self, service, *args):
		return self.event

	def isPlayable(self):
		return self.info and self.info.isPlayable() or False

	def getInfo(self, service, type):
		if type == iServiceInformation.sTimeCreate and not self.isfile:
			return 0
		return self.info and self.info.getInfo(service, type) or 0

	def getInfoObject(self, param1, param2=None):
		if param2:
			if param2 == iServiceInformation.sFileSize:
				if self.isfile:
					try:
						size = os.stat(self.path).st_size
					except OSError:
						# Removed since the list was read
						size = 0
					if size:
						return size
				return self.isdir and (config.EMC.directories_info.value or config.EMC.directories_size_skin.value) and self.__getFolderSize(self.path) or None
			else:
				return self.info and self.info.getInfoObject(param1, param2) or None
		else:
			return self.info and self.info.getInfoObject(param1) or None

	def getTransponderData(self, service):
		return self.info and self.info.getTransponderData(service) or None

	def getFileSize(self, service):
		return self.info and self.info.getFileSize(service) or 0

	def __getFolderSize(self, path):
		folder_size = 0
		if config.EMC.directories_size_skin.value:
			getValues = movieFileCache.getCountSizeFromCache(path)
			if getValues is not None:
				count, size = getValues
				if size is not None:
					folder_size = size * 1024 * 1024 * 1024
		return folder_size


class ServiceEvent:
	def __init__(self, service, serviceInfo):
		self.service = service
		self.serviceInfo = serviceInfo
		self.event = self.serviceInfo.info and self.serviceInfo.info.getEvent(service)
		self.path = service.getPath()
		self.isfile = self.serviceInfo.isfile
		self.ext = self.path and os.path.splitext(self.path)[1].lower()
		self.cutlist = None

	def getBeginTime(self):
		beginTime = None
		if not config.EMC.record_show_real_length.value:
			beginTime = self.event and self.event.getBeginTime()
		if not beginTime and self.isfile and self.serviceInfo.info:
			# The filename can still contain the planned start of a late recording.
			created = self.serviceInfo.info.getInfo(self.service, iServiceInformation.sTimeCreate)
			if created > 0:
				beginTime = created
		if not beginTime:
			dt = self.isfile and hasattr(self.service, "date") and self.service.date or None
			if dt:
				beginTime = datetime.timestamp(dt)
		return beginTime

	def getDuration(self):
		if config.EMC.record_show_real_length.value:
			record = getRecording(self.path)
			beginTime = self.getBeginTime()
			if record and beginTime:
				# EventView derives the scheduled end from begin + duration.
				return max(0, int(record[1] - beginTime))
		return self.getLength()

	def getLength(self):
		# File length is also used for playback and must exclude the timer's remaining time.
		return self.__getDuration()

	def getEventId(self):
		return self.event and self.event.getEventId() or 0

	def getPdcPil(self):
		return self.event and self.event.getPdcPil() or 0

	def getRunningStatus(self):
		return self.event and self.event.getRunningStatus() or 0

	def getEventName(self):
		return self.event and self.event.getEventName() or self.serviceInfo.getName(self.service) or self.service.getName() or ""

	def getShortDescription(self):
		return self.event and self.event.getShortDescription() or ""

	def getExtendedDescription(self):
		return self.__getExtendedDescription()

	def getExtraEventData(self):
		return self.event and self.event.getExtraEventData() or None

	def getEPGSource(self):
		return self.event and self.event.getEPGSource() or None

	def getBeginTimeString(self):
		beginTime = self.getBeginTime()
		dt = beginTime and datetime.fromtimestamp(beginTime)
		if dt:
			if config.EMC.movie_date_format.value:
				return dt.strftime(config.EMC.movie_date_format.value)
			else:
				return dt.strftime("%d.%m.%Y %H:%M")
		else:
			return None

	def getSeriesCRID(self):
		return self.event and self.event.getSeriesCRID() or None

	def getEpisodeCRID(self):
		return self.event and self.event.getEpisodeCRID() or None

	def getRecommendationCRID(self):
		return self.event and self.event.getRecommendationCRID() or None

	def __getDuration(self):
		duration = 0

		# Keep EPG duration optional, but never use the planned timer duration
		# as the real length of a recording that may have started late.
		if not config.EMC.record_show_real_length.value:
			duration = self.event and self.event.getDuration() or 0

		if not duration:
			if self.isfile:
				# What the movie list already read from the .meta file needs no file access. Enigma2
				# opens the recording to check it, and if the .meta file has no valid length it reads
				# the recording to calculate one. The length the player noted in the cut file is
				# at hand, so that one is tried first then.
				snapshot, name = movieFileCache.getSnapshotOf(self.path)
				duration = metaCache.validLength(self.path, snapshot, name)
				if duration == 0:
					duration = self.__getCutListLength()
				if not duration or duration <= 0:
					duration = self.serviceInfo.info and self.serviceInfo.info.getLength(self.service) or 0
			if duration <= 0:
				duration = self.__getCutListLength()
			if duration > 86400:
				duration = 0

		return duration or 0

	def __getExtendedDescription(self):
		extendedDescription = self.event and self.event.getExtendedDescription() or ""

		if not extendedDescription:
			if not self.isfile or not self.event or not self.event.getShortDescription() and not self.serviceInfo.getInfoString(self.service, iServiceInformation.sDescription):
				exts = [".txt"]
				txtpath = getInfoFile(self.path, exts, self.isfile, self.serviceInfo.isdir)[1]

				# read the playlist-entrys to show the list as overview
				if self.isfile and self.ext == ".e2pls":
					plistdesc = ""
					plist = readPlaylist(self.path)
					for x in plist:
						plistdesc += x
					extendedDescription = plistdesc
				else:
					if txtpath:
						try:
							with open(txtpath, "r", encoding="utf-8") as fd:
								txtdescarr = fd.readlines()
						except OSError:
							# Removed in the meantime
							txtdescarr = ""
						except UnicodeDecodeError:
							try:
								with open(txtpath, "r", encoding="latin-1") as fd:
									txtdescarr = fd.readlines()
							except Exception as ex:
								emcDebugOut(f"[EMCService] __getExtendedDescription read latin-1 ({txtpath}): {str(ex)}")
								txtdescarr = ""
						txtdesc = ""
						for line in txtdescarr:
							txtdesc += line
						extendedDescription = txtdesc
					elif config.EMC.show_path_extdescr.value:
						if config.EMC.movie_real_path.value:
							extendedDescription = movieFileCache.realPath(self.path)
						else:
							extendedDescription = self.path
					else:
						extendedDescription = ""
		return extendedDescription

	def __getCutListLength(self):
		if self.cutlist is None:
			if self.serviceInfo.isIdleAutomount():
				self.cutlist = []
			else:
				self.cutlist = self.path and CutList(self.path, self.isfile) or []
		length = self.cutlist and self.cutlist.getCutListLength() or 0
		return length
