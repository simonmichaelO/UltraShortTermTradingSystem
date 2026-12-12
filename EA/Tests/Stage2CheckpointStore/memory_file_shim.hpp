// Test-only MQL file API simulation. This is NOT a Windows/MT5 filesystem.
#include <map>
#include <stdexcept>
constexpr int FILE_READ=1, FILE_WRITE=2, FILE_BIN=4, FILE_ANSI=8;
constexpr int INVALID_HANDLE=-1;
struct Faults {
    bool open_write=false, open_write_error=false, short_write=false, write_error=false, flush=false;
    bool publish=false, publish_after=false, race_destination=false;
    int open_read_at=0, read_at=0, corrupt_at=0, size_at=0, close_at=0;
} faults;
std::map<string,string> files;
struct Handle { string name; bool write; };
std::map<int,Handle> handles;
int last_error=0, next_handle=1, read_opens=0, reads=0, sizes=0, closes=0;
int moves=0, file_calls=0, writes=0;
void ResetLastError() { last_error=0; }
int GetLastError() { return last_error; }
void checked_name(const string &s) {
    if(s.rfind("tickframe_cp_",0)!=0 || s.find('/')!=string::npos || s.find('\\')!=string::npos)
        throw std::runtime_error("Unexpected test file path");
}
bool FileIsExist(const string &name,int common) {
    file_calls++; checked_name(name);
    if(common!=0) throw std::runtime_error("Common filesystem forbidden");
    return files.count(name)!=0;
}
int FileOpen(const string &name,int flags) {
    file_calls++; checked_name(name);
    bool write=(flags==(FILE_WRITE|FILE_BIN|FILE_ANSI));
    if(!write && flags!=(FILE_READ|FILE_BIN|FILE_ANSI))
        throw std::runtime_error("Unexpected file flags");
    if((write && faults.open_write) || (!write && ++read_opens==faults.open_read_at)) {
        last_error=1; return INVALID_HANDLE;
    }
    if(write) files[name]="";
    else if(!files.count(name)) { last_error=1; return INVALID_HANDLE; }
    int h=next_handle++; handles[h]={name,write};
    if(write && faults.open_write_error) last_error=1;
    return h;
}
unsigned long FileSize(int h) {
    file_calls++; sizes++;
    if(sizes==faults.size_at) { last_error=1; return 0; }
    return files.at(handles.at(h).name).size();
}
string FileReadString(int h,int n) {
    file_calls++; reads++;
    if(reads==faults.read_at) { last_error=1; return ""; }
    string data=files.at(handles.at(h).name).substr(0,n);
    if(reads==faults.corrupt_at && !data.empty()) data[0]='X';
    return data;
}
unsigned int FileWriteString(int h,const string &data,int n) {
    file_calls++; writes++;
    if(faults.write_error) { last_error=1; return 0; }
    int actual=faults.short_write ? n-1 : n;
    files.at(handles.at(h).name)=data.substr(0,actual);
    return static_cast<unsigned int>(actual);
}
void FileFlush(int) { file_calls++; if(faults.flush) last_error=1; }
void FileClose(int h) {
    file_calls++; closes++; handles.erase(h);
    if(closes==faults.close_at) last_error=1;
}
bool FileMove(const string &from,int common,const string &to,int flags) {
    file_calls++; moves++; checked_name(from); checked_name(to);
    if(common!=0 || flags!=0) throw std::runtime_error("Overwrite/common flag forbidden");
    if(faults.race_destination) files[to]="independent-existing-record";
    if(faults.publish || files.count(to)) { last_error=1; return false; }
    files[to]=files.at(from); files.erase(from);
    if(faults.publish_after) { last_error=1; return false; }
    return true;
}
void reset_fs() {
    files.clear(); handles.clear(); faults=Faults(); last_error=0; next_handle=1;
    read_opens=reads=sizes=closes=moves=file_calls=writes=0;
}
