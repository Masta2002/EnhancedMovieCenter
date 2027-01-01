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
import os
from time import time
from enigma import eTimer
from Components.config import config
from .EMCTasker import emcTasker


class EMCMountPoints:
	def __init__(self):
		self.mountPointDeviceCache = {}

		self.postWakeHDDtimer = eTimer()
		self.postWakeHDDtimer.callback.append(self.postWakeHDDtimerTimeout)

		self.postWakeHDDtimerActive = False
		self.postWakeHDDtimerDevice = ""

		self.procMounts = {}
		self.procMountsTime = 0
		self.automounts = False

	def __readProcMounts(self):
		# The table changes whenever the automounter mounts or expires something,
		# so it is only reused for a moment (reading it is a local operation).
		now = time()
		if now - self.procMountsTime < 1 and now >= self.procMountsTime:
			return self.procMounts
		mounts = {}
		automounts = False
		try:
			with open("/proc/mounts", "r", errors="replace") as fd:
				for line in fd:
					fields = line.split()
					if len(fields) < 4:
						continue
					# The last file system mounted on a path is the visible one
					mounts[fields[1].replace("\\040", " ")] = (fields[2], fields[3].split(","))
					if fields[2] == "autofs":
						automounts = True
		except OSError:
			pass
		self.procMounts = mounts
		self.procMountsTime = now
		self.automounts = automounts
		return mounts

	def hasAutomounts(self):
		self.__readProcMounts()
		return self.automounts

	def idleAutomount(self, path):
		"""The automount point with nothing mounted on it that path (a real path) is or
		lies below, None if there is none."""
		mounts = self.__readProcMounts()
		if not self.automounts:
			return None
		path = path.rstrip("/") or "/"
		probe = path
		while True:
			entry = mounts.get(probe)
			if entry is not None:
				if entry[0] != "autofs":
					# A file system is mounted here
					return None
				if "indirect" not in entry[1]:
					# A direct or offset trigger, covered by a file system once it is mounted
					return probe
				if probe == path:
					# The root of an indirect map only lists its keys
					return None
				# Below the root of an indirect map every directory without a mount is a trigger
				end = path.find("/", len(probe.rstrip("/")) + 1)
				return path if end == -1 else path[:end]
			if probe == "/":
				return None
			probe = os.path.dirname(probe)

	def isIdleAutomount(self, path, fromPath=None):
		"""True if a look at the directory path (a real path) makes the automounter mount a share.

		That takes a moment for a server that is running and blocks for seconds if it is
		not, so nothing should look into such a directory just to decorate the list.

		fromPath is the real path of the directory the entry is listed in. If that is on
		the same share, the share was in use a moment ago and has merely expired. Then it
		is mounted again for whatever is looked up, as it always was."""
		trigger = self.idleAutomount(path)
		if trigger is None:
			return False
		return fromPath is None or self.idleAutomount(fromPath) != trigger

	def isNetworkPath(self, path):
		"""True if the directory path is on a network share (or below an automount point)."""
		mounts = self.__readProcMounts()
		probe = os.path.realpath(path)
		while probe not in mounts and probe not in ("/", ""):
			probe = os.path.dirname(probe)
		fstype = mounts.get(probe, ("",))[0]
		return fstype in ("autofs", "davfs", "9p") or fstype.startswith(("nfs", "cifs", "smb", "fuse."))

	def mountpoint(self, path, first=True):
		if first:
			path = os.path.realpath(path)
		if os.path.ismount(path) or len(path) == 0:
			return path
		return self.mountpoint(os.path.dirname(path), False)

	def getMountPointDevice(self, path):
		from Components.Harddisk import getProcMounts
		procMounts = getProcMounts()
		device = ""
		for x in procMounts:
			for entry in x:
				if path == entry:
					device = x[0]
		return device

	def getMountPointDeviceCached(self, path):
		if path in self.mountPointDeviceCache:
			mountPointDevice = self.mountPointDeviceCache[path]
		else:
			mountPoint = self.mountpoint(path)
			mountPointDevice = self.getMountPointDevice(mountPoint)
			self.mountPointDeviceCache[path] = mountPointDevice
		return mountPointDevice

	def postWakeHDDtimerStart(self, path):
		self.postWakeHDDtimer.stop()
		self.postWakeHDDtimer.start(500 * int(config.usage.hdd_standby.value), True)  # within 50% of the configured standby time after waking the HDD, this timer indicates that the HDD is active (we know it better than the harddiskmanager)
		self.postWakeHDDtimerActive = True
		self.postWakeHDDtimerDevice = self.getMountPointDeviceCached(path)

	def postWakeHDDtimerTimeout(self):
		self.postWakeHDDtimer.stop()
		self.postWakeHDDtimerActive = False

	def isExtHDDSleeping(self, path, MovieCenterInst):
		isExtHDDSleeping = False
		device = self.getMountPointDeviceCached(path)
		if not (self.postWakeHDDtimerActive and self.postWakeHDDtimerDevice == device):
			try:
				from Components.Harddisk import harddiskmanager
				for hdd in harddiskmanager.HDDList():
					if device.startswith(hdd[1].getDeviceName()):
						isExtHDDSleeping = hdd[1].isSleeping()
						break
			except:
				pass
		return isExtHDDSleeping

	def wakeHDD(self, path, postWakeCommand):
		association = []
		association.append((postWakeCommand, path))
		#wake the device a path is residing on by reading a random sector
		emcTasker.shellExecute("dd if=`df " + path + " | awk 'NR == 2 {print $1}'` bs=4096 count=1 of=/dev/null skip=$[($[RANDOM] + 32768*$[RANDOM]) % 1048576];echo 'wakeDevice finished'", association, False)


mountPoints = EMCMountPoints()

#****************************************************************************************
