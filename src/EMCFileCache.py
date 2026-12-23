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

from os import O_DIRECTORY, O_RDONLY, close as os_close, open as os_open, scandir, supports_fd
from os.path import dirname, isfile, isdir, islink, exists, realpath
from time import localtime, time

from Components.config import config

MinCacheLimit = config.EMC.min_file_cache_limit.getValue()

SLIM_NAMES = (".meta", ".eit")

# What was found out by looking into a sub directory (no DVD or bluray structure, no
# dir.lock) is reused as long as the time of the directory is unchanged, because
# adding or removing an entry changes it. Two limits for the cases where that is not
# enough: nothing is kept about a directory that was changed a moment ago (it may
# still be filled), and everything is looked up again after a while (some file
# systems, e.g. FAT, do not update the time of a directory).
DIR_FACTS_SETTLE = 600  # seconds
DIR_FACTS_TTL = 900  # seconds
DIR_FACTS_MAX = 20000  # entries


class DirSnapshot:
	"""What a single pass over a directory told us.

	The listing already carries the type of every entry, so nothing has to be asked
	again per entry. That matters on network shares, where every isdir(), isfile(),
	islink() or exists() is at least one round trip to the server and where asking
	for a name that does not exist is the most expensive question of all.

	A snapshot describes the directory at the time it was read. Entries may appear,
	change or vanish at any time afterwards (recordings, file operations on the
	server), so everything taken from it has to cope with files that are gone and is
	only as current as the movie list that was built from the same listing."""

	def __init__(self, path):
		self.path = path
		self.time = time()
		self.complete = False  # False if the listing failed or broke off
		self.slim = False  # True if only the names of .meta and .eit files were kept
		self.names = set()  # every name in the directory
		self.dirs = []  # directories and links to directories
		self.media = {}  # name -> extension of the media files, links to files included
		self.links = set()  # symbolic links, dead ones included
		self.stats = {}  # name -> os.stat_result of the media files and the .meta files
		self.metas = {}  # name of a .meta file -> its values, if it was read with the listing
		self.resolved = None  # real path of the directory, once it was asked for
		self.dirset = None

	def realPath(self, name=None):
		"""Real path of the directory or of one of its entries. Only links need to be resolved."""
		if self.resolved is None:
			self.resolved = realpath(self.path)
		if name is None:
			return self.resolved
		if name in self.links:
			return realpath(self.path + "/" + name)
		return self.resolved.rstrip("/") + "/" + name

	def mayHave(self, name):
		"""False only if the listing shows that the directory had no entry of this name."""
		if name in self.names:
			return True
		return not self.complete or (self.slim and not name.endswith(SLIM_NAMES))

	def isDir(self, name):
		"""True or False if the listing told it, None if it did not."""
		if self.slim:
			return None
		if self.dirset is None:
			self.dirset = set(self.dirs)
		if name in self.dirset:
			return True
		if name in self.names or self.complete:
			return False
		return None

	def isFile(self, name):
		"""True or False if the listing told it, None if it did not."""
		if self.slim:
			return None
		if name in self.media:
			return True
		if self.isDir(name):
			return False
		if name not in self.names and self.complete:
			return False  # no such entry
		return None  # an entry the listing was not asked about in detail

	def makeSlim(self):
		"""Keep only what the list build needs, for walks over many directories."""
		if not self.slim:
			self.slim = True
			self.names = {name for name in self.names if name.endswith(SLIM_NAMES)}
			self.dirs = []
			self.dirset = None


def scanDirectory(path, mediaExts=frozenset(), statDirs=False, onMeta=None):
	"""Read a directory once.

	Size and time are fetched for the files with one of the extensions in mediaExts
	and for .meta files, with statDirs also for the directories. That is done while
	the listing is read: a network file system has just received these attributes
	with the listing and answers from there, later it would have to ask the server
	again for every single file.

	onMeta(snapshot, name, st) is called for every .meta file. For the same reason this
	is the cheapest moment to read one: its attributes do not have to be confirmed first."""
	snapshot = DirSnapshot(path)
	names = snapshot.names
	links = snapshot.links
	stats = snapshot.stats
	dirs = snapshot.dirs
	media = snapshot.media
	fd = None
	try:
		if scandir in supports_fd:
			# Relative to the open directory the attributes of an entry are
			# found without walking down the whole path again
			fd = os_open(path, O_RDONLY | O_DIRECTORY)
		with scandir(path if fd is None else fd) as entries:
			for entry in entries:
				name = entry.name
				names.add(name)
				try:
					if entry.is_symlink():
						links.add(name)
					if entry.is_dir():
						dirs.append(name)
						if statDirs:
							stats[name] = entry.stat()
					elif entry.is_file():
						dot = name.rfind(".")
						if dot > 0:
							ext = name[dot:].lower()
							if ext in mediaExts:
								if name[:dot].strip("."):  # ".." + extension is a name without extension
									stats[name] = entry.stat()
									media[name] = ext
							elif ext == ".meta":
								st = stats[name] = entry.stat()
								if onMeta is not None:
									onMeta(snapshot, name, st)
				except OSError:
					# The entry vanished or cannot be reached, treat it like a dead link.
					pass
		snapshot.complete = True
	except OSError as ex:
		# Share gone, access denied or the directory was removed while reading.
		# What was read so far is still shown.
		print(f"[EMC] scanDirectory {path}: {ex}")
	finally:
		if fd is not None:
			try:
				os_close(fd)
			except OSError:
				pass
	return snapshot


idx_isLink = 0
idx_isDir = 1
idx_isFile = 2
idx_Date = 3
idx_realpath = 4
idx_num = 5


class EMCFileCache():
	def __init__(self):
		self.cacheDirectoryList = {}
		self.cacheFileList = {}
		self.cacheAttributeList = {}
		self.cacheCountSizeList = {}
		self.snapshots = {}
		self.dirLocks = {}  # directory -> (has dir.lock, time asked, time of the directory or None)
		self.noStructs = {}  # directory -> (time of the directory, checks made, time asked)
		self.bluIsos = {}  # image file -> is a bluray image

	def dirFact(self, facts, pathname, snapshot=None, name=None):
		"""Entry of facts (dirLocks or noStructs) for a directory, and the time of the directory
		as its parent's listing delivered it (None if unknown or changed a moment ago)."""
		if snapshot is None:
			snapshot, name = self.getSnapshotOf(pathname)
		st = snapshot.stats.get(name) if snapshot is not None else None
		mtime = st.st_mtime_ns if st is not None and time() - st.st_mtime > DIR_FACTS_SETTLE else None
		if len(facts) > DIR_FACTS_MAX:
			facts.clear()
		return facts.get(pathname), mtime

	def forgetDirFacts(self, path):
		"""Forget what is known about a directory and the directories in it."""
		prefix = path.rstrip("/") + "/"
		start = len(prefix)
		for facts in (self.dirLocks, self.noStructs):
			for pathname in [p for p in facts if p == path or (p.startswith(prefix) and p.find("/", start) == -1)]:
				del facts[pathname]

	def setSnapshot(self, snapshot):
		self.snapshots[snapshot.path] = snapshot

	def getSnapshot(self, path):
		return self.snapshots.get(path)

	def getSnapshotOf(self, pathname):
		"""Snapshot of the directory that holds pathname and the name inside it, or (None, name)."""
		directory = dirname(pathname)
		name = pathname[len(directory):].lstrip("/")
		if name in ("", ".", ".."):
			# Not an entry of a listing
			return None, name
		return self.snapshots.get(directory), name

	def delSnapshot(self, path):
		self.snapshots.pop(path, None)

	def noteFile(self, pathname):
		"""A file is being created without the directory being read again, e.g. the
		.cuts file of a movie that is played. From now on it is looked for again."""
		snapshot, name = self.getSnapshotOf(pathname)
		if snapshot is not None:
			snapshot.names.add(name)

	def mayExist(self, pathname):
		"""False if the listing of its directory shows that pathname did not exist.
		Saves asking for a file that is known not to be there."""
		snapshot, name = self.getSnapshotOf(pathname)
		return snapshot is None or snapshot.mayHave(name)

	def knownType(self, pathname):
		"""(isfile, isdir) as the listing of the directory told it, else (None, None)."""
		snapshot, name = self.getSnapshotOf(pathname)
		if snapshot is None:
			return None, None
		return snapshot.isFile(name), snapshot.isDir(name)

	def slimSnapshot(self, path):
		snapshot = self.snapshots.get(path)
		if snapshot is not None:
			snapshot.makeSlim()

	def keepSnapshots(self, paths):
		"""Forget all snapshots except the ones of the given directories and of
		the directories whose listing is cached."""
		for path in [p for p in self.snapshots if p not in paths and p not in self.cacheFileList]:
			del self.snapshots[path]
		if not paths:
			# A directory is read again
			self.bluIsos = {}

	def addCountSizeToCache(self, path, count, size):
#		print "EMC addCountSizeToCache", path
		if path in self.cacheCountSizeList:
			lastcount, lastsize = self.cacheCountSizeList[path]
			if lastcount != count or lastsize != size:
				del self.cacheCountSizeList[path]
				self.cacheCountSizeList[path] = count, size
		else:
			self.cacheCountSizeList[path] = count, size
#		print "EMC addCountSizeToCache", self.cacheCountSizeList

	def getCountSizeFromCache(self, path):
		if path in self.cacheCountSizeList:
			return self.cacheCountSizeList[path]
		else:
			return None
#		print "EMC getCountSizeFromCache", self.cacheCountSizeList

	def delcacheCountSizeList(self):
		self.cacheCountSizeList = {}
		print(f"EMC delete cacheCountSizeList {self.cacheCountSizeList}")

	def delcacheCountSizeListEntriesOnFileOp(self, path):
		#print "EMC delcacheCountSizeListEntriesOnFileOp",path
		rescanPaths = []
		if path:
			for k in self.cacheCountSizeList.keys():
				if (k + "/").startswith(path + "/") or (path + "/").startswith(k + "/"):  # drop dirs containing path, but not "a/bc" when path is "a/bcd/e", therefore append "/"
					rescanPaths.append(k)
					#print "EMC delcacheCountSizeListEntriesOnFileOp IS  deleting",k," due to OP on path ",path
				#else:
					#print "EMC delcacheCountSizeListEntriesOnFileOp NOT deleting",k," due to OP on path ",path
			for k in rescanPaths:
				del self.cacheCountSizeList[k]
		return rescanPaths

	def IsPathInCountSizeList(self, path):
		if path in self.cacheCountSizeList:
			return True
		else:
			return False

	def addPathToCache(self, path, subdirlist, filelist, MovieCenterInst):
		if config.EMC.files_cache.value:
			print(f"EMC addPathToCache {path}")
			if (len(subdirlist) > MinCacheLimit) or (len(filelist) > MinCacheLimit):
				# What the listing of the directory already told is not asked again per entry.
				# Entries that are not direct members (DVD and movie structures) are.
				snapshot = self.snapshots.get(path)
				prefix = path.rstrip("/") + "/"
				self.cacheDirectoryList[path] = subdirlist
				for p, n, e in subdirlist:
					if p not in self.cacheAttributeList:
						AttributeList = [None] * idx_num
						AttributeList[idx_isDir] = True  # we are in subdirlist
						AttributeList[idx_isFile] = False  # we are in subdirlist
						if snapshot is not None and p == prefix + n:
							st = snapshot.stats.get(n)
							AttributeList[idx_isLink] = n in snapshot.links
							AttributeList[idx_Date] = st and localtime(st.st_mtime)[:5] or exists(p) and MovieCenterInst.checkDate(p, True)
							AttributeList[idx_realpath] = snapshot.realPath(n)  # for dirs only
						else:
							AttributeList[idx_isLink] = islink(p)
							AttributeList[idx_Date] = exists(p) and MovieCenterInst.checkDate(p, True)
							AttributeList[idx_realpath] = realpath(p)  # for dirs only
						self.cacheAttributeList[p] = AttributeList
				self.cacheFileList[path] = filelist
				for p, n, e in filelist:
					if p not in self.cacheAttributeList:
						AttributeList = [None] * idx_num
						AttributeList[idx_isDir] = False  # we are in filelist, no entry is a real directrory ...
						st = snapshot.stats.get(n) if snapshot is not None and p == prefix + n and n in snapshot.media else None
						if st is not None:
							AttributeList[idx_isLink] = n in snapshot.links
							AttributeList[idx_isFile] = True
							AttributeList[idx_Date] = st[8]
						else:
							AttributeList[idx_isLink] = islink(p)
							AttributeList[idx_isFile] = isfile(p)  # ... but filelist might contain virtual directories
							AttributeList[idx_Date] = exists(p) and MovieCenterInst.checkDate(p, False)
						#AttributeList[idx_realpath] = realpath(p) #for dirs only
						self.cacheAttributeList[p] = AttributeList
			else:
				if path in self.cacheDirectoryList:
					self.deleteAssociatedListEntries(self.cacheDirectoryList[path])
					del self.cacheDirectoryList[path]
				if path in self.cacheFileList:
					self.deleteAssociatedListEntries(self.cacheFileList[path])
					del self.cacheFileList[path]
#		self.debugPrintDirCache()
#		self.debugPrintFileCache()
#		self.debugPrintFileAttributeCache()

	def addRecToCacheFileList(self, path, rec):
		if config.EMC.files_cache.value:
			if path in self.cacheFileList:
				filelist = self.cacheFileList[path]
				filelist.append(rec)
				del self.cacheFileList[path]
				self.cacheFileList[path] = filelist

	def getCacheForPath(self, path):
		print(f"EMC getCacheForPath {path}")
		if config.EMC.files_cache.value and path in self.cacheDirectoryList and path in self.cacheFileList:
			subdirlist = self.cacheDirectoryList[path]
			filelist = self.cacheFileList[path]
#			self.debugPrintDirCache()
#			self.debugPrintFileCache()
#			self.debugPrintFileAttributeCache()
			return subdirlist, filelist
		else:
			return None, None

	def isLink(self, path):
		isLink = None
		if config.EMC.files_cache.value and (path in self.cacheAttributeList):
			isLink = self.cacheAttributeList[path][idx_isLink]
		if isLink is None:
			# The listing of the directory told which entries are links
			snapshot, name = self.getSnapshotOf(path)
			if snapshot is not None and (name in snapshot.links or (name in snapshot.names and not snapshot.slim)):
				isLink = name in snapshot.links
		if isLink is None:
			isLink = islink(path)
		return isLink

	def isDir(self, path):
		isDir = None
		if (config.EMC.check_dead_links.value != "always") and config.EMC.files_cache.value and (path in self.cacheAttributeList):
			isDir = self.cacheAttributeList[path][idx_isDir]
		if isDir is None:
			isDir = isdir(path)
		return isDir

	def isFile(self, path):
		isFile = None
		if (config.EMC.check_dead_links.value != "always") and config.EMC.files_cache.value and (path in self.cacheAttributeList):
			isFile = self.cacheAttributeList[path][idx_isFile]
		if isFile is None:
			isFile = isfile(path)
		return isFile

	def realPath(self, path):
		_realpath = None
		if config.EMC.files_cache.value and (path in self.cacheAttributeList):
			_realpath = self.cacheAttributeList[path][idx_realpath]
		if _realpath is None:
			# Below a directory that was listed only links have to be resolved
			snapshot, name = self.getSnapshotOf(path)
			if snapshot is not None and name and (name in snapshot.names or name in snapshot.links):
				_realpath = snapshot.realPath(name)
		if _realpath is None:
			_realpath = realpath(path)
		return _realpath

	def getDateInfoFromCacheForPath(self, path):
		if config.EMC.files_cache.value and (path in self.cacheAttributeList):
			return self.cacheAttributeList[path][idx_Date]
		else:
			return None

	def getDirsFromCacheForPath(self, path):
		if config.EMC.files_cache.value and path in self.cacheDirectoryList:
			subdirlist = self.cacheDirectoryList[path]
			return subdirlist
		else:
			return None

	def getFilesFromCacheForPath(self, path):
		if config.EMC.files_cache.value and path in self.cacheFileList:
			filelist = self.cacheFileList[path]
			return filelist
		else:
			return None

	def IsPathInCache(self, path):
		if config.EMC.files_cache.value and path in self.cacheDirectoryList and path in self.cacheFileList:
			return True
		else:
			return False

	def IsPathWithDirsInCache(self, path):
		if config.EMC.files_cache.value and path in self.cacheDirectoryList:
			return True
		else:
			return False

	def IsPathWithFilesInCache(self, path):
		if config.EMC.files_cache.value and path in self.cacheFileList:
			return True
		else:
			return False

	def delPathFromCache(self, path):
		if len(path) > 1 and path[-1] == "/":
			path = path[:-1]
		print(f"EMC delPathFromCache {path}")
		self.snapshots.pop(path, None)
		self.forgetDirFacts(path)
		self.bluIsos = {}
		if path in self.cacheDirectoryList:
			self.deleteAssociatedListEntries(self.cacheDirectoryList[path])
			del self.cacheDirectoryList[path]
		if path in self.cacheFileList:
			self.deleteAssociatedListEntries(self.cacheFileList[path])
			del self.cacheFileList[path]
#		self.debugPrintDirCache()
#		self.debugPrintFileCache()
#		self.debugPrintFileAttributeCache()

	def delPathFromDirCache(self, path):
		if len(path) > 1 and path[-1] == "/":
			path = path[:-1]
		if path in self.cacheDirectoryList:
			self.deleteAssociatedListEntries(self.cacheDirectoryList[path])
			del self.cacheDirectoryList[path]

	def delPathFromFileCache(self, path):
		if len(path) > 1 and path[-1] == "/":
			path = path[:-1]
		if path in self.cacheFileList:
			self.deleteAssociatedListEntries(self.cacheFileList[path])
			del self.cacheFileList[path]

	def debugPrintFileCache(self):
		print("cacheFileList:")
		for p in self.cacheFileList:
			print(f"{p} {self.cacheFileList[p]}")
		print("")

	def debugPrintDirCache(self):
		print("cacheDirectoryList:")
		for p in self.cacheDirectoryList:
			print(f"{p} {self.cacheDirectoryList[p]}")
		print("")

	def debugPrintFileAttributeCache(self):
		print("cacheAttributeList:")
		for p in self.cacheAttributeList:
			print(f"{p} {self.cacheAttributeList[p]}")
		print("")

	def deleteAssociatedListEntries(self, list):
		for p, n, e in list:
			if p in self.cacheAttributeList and (config.EMC.check_dead_links.value != "only_initially"):
				del self.cacheAttributeList[p]


movieFileCache = EMCFileCache()
