#!/bin/sh
# Downloads the official MongoDB server into .local/ (macOS on Apple silicon). Nothing is installed system-wide.
set -e
cd "$(dirname "$0")/.."
mkdir -p .local/mongo
curl -f -o .local/mongo.tgz https://fastdl.mongodb.org/osx/mongodb-macos-arm64-8.0.16.tgz
tar xzf .local/mongo.tgz -C .local/mongo --strip-components=1
rm .local/mongo.tgz
.local/mongo/bin/mongod --version
