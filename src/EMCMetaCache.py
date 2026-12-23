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
# Cache for the values the movie list needs from the .meta file of a recording.
#
# Building the list used to create a ServiceInfo per recording. For a recording
# that opens the .meta file, looks for a .txt file next to it and, for the length,
# opens the recording itself. On a network share every one of these is one or more
# round trips, and looking for files that do not exist is the slowest of them.
#
# The list now reads the directory once (see DirSnapshot) and gets size and time
# of the recordings and their .meta files with that listing. An entry of this
# cache is used as long as size and time of the .meta file are unchanged, so a
# directory that was read before costs no file access per recording at all, and a
# changed .meta file is noticed the next time the directory is read.
#
# The cache always lives in memory. If config.EMC.meta_cache is set it is also
# kept in a file, so the first visit of a directory after a restart is fast too.

import json
import os
from time import time

from Components.config import config

from .EMCTasker import emcDebugOut

CACHE_FILE = "/etc/enigma2/emc-metacache.json"
CACHE_VERSION = 2
MIN_AGE = 120  # seconds, a younger .meta file may still be written to
META_MAX = 16384  # bytes, the lines the list needs are the first ones

# Index of the values of an entry
META_REF = 0
META_NAME = 1
META_DESCRIPTION = 2
META_CREATED = 3
META_LENGTH = 4  # in pts (1/90000 s) as in the file
META_FILESIZE = 5


def atoi(text):
	"""Leading integer of a line, 0 if there is none (like the C function)."""
	text = text.strip()
	end = 1 if text[:1] in ("-", "+") else 0
	while end < len(text) and text[end].isdigit():
		end += 1
	try:
		return int(text[:end])
	except ValueError:
		return 0


def readMeta(path):
	"""Read the values the movie list needs from path + ".meta".

	Follows eDVBMetaParser::parseMeta: one value per line, service reference, name,
	description, time of creation, tags, length and file size. Returns None if
	there is no readable .meta file, which includes a file that vanished since the
	directory was read."""
	try:
		# Plain open, read and close: each is one round trip on a network share
		fd = os.open(path + ".meta", os.O_RDONLY)
		try:
			data = os.read(fd, META_MAX)
		finally:
			os.close(fd)
	except OSError:
		return None
	try:
		text = data.decode("utf-8")
	except UnicodeDecodeError:
		text = data.decode("latin-1")
	lines = text.split("\n")
	if len(data) == META_MAX:
		lines.pop()  # may be cut off

	def line(index):
		return lines[index].rstrip("\r") if index < len(lines) else ""

	return [line(0), line(1), line(2), atoi(line(3)), atoi(line(5)), atoi(line(6))]


def nameFromFilename(filename):
	"""Name of a recording that has none in its .meta file.

	Follows eStaticServiceDVBPVRInformation::getName, so the list shows the same
	title as before for 'YYYYMMDD HHMM - channel - name.ts'."""
	name = filename
	if len(name) > 19 and name[8] == " " and name[13] == " " and name[14] == "-" and name[15] == " " and name[0].isdigit():
		dash = name.find(" - ", 16)
		if dash != -1:
			name = name[dash + 3:]
		if len(name) >= 3 and name[-3] == ".":
			name = name[:-3]
	return name


class EMCMetaCache:
	def __init__(self):
		self.entries = None  # path -> [signature, values]
		self.dirty = False

	def __load(self):
		self.entries = {}
		if not config.EMC.meta_cache.value:
			return
		try:
			with open(CACHE_FILE, encoding="utf-8") as fd:
				data = json.load(fd)
			if data.get("version") == CACHE_VERSION and isinstance(data.get("entries"), dict):
				for path, entry in data["entries"].items():
					if isinstance(entry, list) and len(entry) == 2 and isinstance(entry[1], list) and len(entry[1]) == 6:
						self.entries[path] = entry
		except FileNotFoundError:
			pass
		except Exception as ex:
			emcDebugOut(f"[EMCMetaCache] load: {ex}")

	def prefetch(self, snapshot, name, st):
		"""Called for every .meta file while its directory is read: read it now if it is new or changed."""
		if self.entries is None:
			self.__load()
		path = snapshot.path.rstrip("/") + "/" + name[:-5]
		signature = [st.st_size, st.st_mtime_ns]
		entry = self.entries.get(path)
		if entry and entry[0] == signature:
			return
		values = readMeta(path)
		if values is not None:
			snapshot.metas[name] = values
			# A file that is still being written may change without getting a new time
			# or size, so it is read again until it has settled.
			if time() - st.st_mtime >= MIN_AGE:
				self.entries[path] = [signature, values]
				self.dirty = True
			elif self.entries.pop(path, None) is not None:
				self.dirty = True

	def lookup(self, path, name, snapshot):
		"""Values of the .meta file of the recording 'name' in the directory of the snapshot.

		Returns None if the recording has no .meta file. The file is only read if
		it is new or its size or time differ from the cached ones."""
		if self.entries is None:
			self.__load()
		meta = name + ".meta"
		if meta not in snapshot.names:
			if not snapshot.complete:
				# The listing broke off, so the file may be there all the same
				return readMeta(path)
			if self.entries.pop(path, None) is not None:
				self.dirty = True
			return None
		st = snapshot.stats.get(meta)
		signature = [st.st_size, st.st_mtime_ns] if st else None
		entry = self.entries.get(path)
		if entry and signature and entry[0] == signature:
			return entry[1]
		values = snapshot.metas.get(meta)
		if values is not None:
			return values
		values = readMeta(path)
		if values is None:
			# Listed a moment ago but gone or unreadable now
			if self.entries.pop(path, None) is not None:
				self.dirty = True
			return None
		# A file that is still being written may change without getting a new time
		# or size, so it is read again until it has settled.
		if signature and time() - st.st_mtime >= MIN_AGE:
			self.entries[path] = [signature, values]
			self.dirty = True
		elif self.entries.pop(path, None) is not None:
			self.dirty = True
		return values

	def validLength(self, path, snapshot, name):
		"""Length in seconds of the recording 'name' as its .meta file knows it.

		0 if the .meta file has no length that is valid for the size of the recording,
		None if nothing is known (not a recording of a directory that was read)."""
		entry = self.entries.get(path) if self.entries is not None and snapshot is not None else None
		st = snapshot.stats.get(name) if entry is not None else None
		if st is None:
			return None
		values = entry[1]
		if values[META_LENGTH] > 0 and values[META_FILESIZE] == st.st_size:
			return values[META_LENGTH] // 90000
		return 0

	def finish(self, currentPath, filelist):
		"""Drop the entries of recordings that are gone and save the cache if it is kept in a file."""
		if self.entries is None:
			return
		if currentPath:
			prefix = currentPath.rstrip("/") + "/"
			start = len(prefix)
			present = {path for path, filename, ext in filelist}
			for path in [p for p in self.entries if p.startswith(prefix) and p.find("/", start) == -1 and p not in present]:
				del self.entries[path]
				self.dirty = True
		if not self.dirty or not config.EMC.meta_cache.value:
			return
		tmp = CACHE_FILE + ".tmp"
		try:
			with open(tmp, "w", encoding="utf-8") as fd:
				json.dump({"version": CACHE_VERSION, "entries": self.entries}, fd)
				fd.flush()
				os.fsync(fd.fileno())
			os.replace(tmp, CACHE_FILE)
			self.dirty = False
		except Exception as ex:
			emcDebugOut(f"[EMCMetaCache] save: {ex}")


metaCache = EMCMetaCache()
