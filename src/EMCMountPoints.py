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

	def isIdleAutomount(self, path):
		"""True if path (a real path) is an automount point with nothing mounted on it.

		Any look into such a directory makes the automounter mount it. That takes a
		moment for a server that is running and blocks for seconds if it is not, so
		nothing should look into it just to decorate the list."""
		mounts = self.__readProcMounts()
		if not self.automounts:
			return False
		path = path.rstrip("/") or "/"
		entry = mounts.get(path)
		if entry is not None:
			# A direct or offset trigger, covered by a file system once it is mounted
			return entry[0] == "autofs" and "indirect" not in entry[1]
		parent = mounts.get(os.path.dirname(path))
		# Below the root of an indirect map every directory without a mount is a trigger
		return parent is not None and parent[0] == "autofs" and "indirect" in parent[1]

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
